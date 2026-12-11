// SPDX-License-Identifier: Apache-2.0
// Six independent initiators, eight backpressured memory targets and a transaction scoreboard.
`timescale 1ps/1ps
module tb;
  localparam NS=6, NT=8, WORDS=512, PER_SOURCE=8;
  reg clk_i=0, rst_ni=0, active=0, readback=0;
  integer period_ps, seed, max_cycles, cycle=0;
  time started;
  initial begin
    if (!$value$plusargs("period_ps=%d",period_ps) || !$value$plusargs("seed=%d",seed) ||
        !$value$plusargs("max_cycles=%d",max_cycles) || period_ps<2 || max_cycles<1)
      $fatal(1,"missing or invalid execution parameters");
    forever begin #(period_ps/2) clk_i=1; #(period_ps-period_ps/2) clk_i=0; end
  end

  reg [NS*77-1:0] s_aw=0; reg [NS*78-1:0] s_w=0; reg [NS*71-1:0] s_ar=0;
  wire [NS*12-1:0] s_b; wire [NS*77-1:0] s_r;
  reg [NS-1:0] s_aw_valid=0, s_w_valid=0, s_ar_valid=0, s_b_ready=0, s_r_ready=0;
  wire [NS-1:0] s_aw_ready, s_w_ready, s_ar_ready, s_b_valid, s_r_valid;
  wire [NT*80-1:0] m_aw; wire [NT*78-1:0] m_w; wire [NT*74-1:0] m_ar;
  reg [NT*15-1:0] m_b=0; reg [NT*80-1:0] m_r=0;
  wire [NT-1:0] m_aw_valid,m_w_valid,m_ar_valid,m_b_ready,m_r_ready;
  reg [NT-1:0] m_aw_ready=0,m_w_ready=0,m_ar_ready=0,m_b_valid=0,m_r_valid=0;
  axi_bc12 dut (.*);

  // Six initiators collide at targets zero and one, then span all target windows.
  function automatic integer target_for(input integer src,seq);
    if (seq==PER_SOURCE) target_for=NT;
    else if(seq<2) target_for=seq;
    else target_for=(src+seq+(seed&7))%NT;
  endfunction
  function automatic integer length_for(input integer src,seq);
    length_for=seq==PER_SOURCE ? 1 : 1+(src+seq)%3;
  endfunction
  function automatic integer word_for(input integer src,seq,input bit preread);
    word_for=(preread?256:0)+(src*PER_SOURCE+seq)*4;
  endfunction
  function automatic [31:0] address_for(input integer src,seq,input bit preread);
    address_for=(seq==PER_SOURCE ? 32'h2000_0000 : 32'h1000_0000+target_for(src,seq)*65536)
                +word_for(src,seq,preread)*8;
  endfunction
  function automatic [4:0] id_for(input integer seq);
    case(seq%4) 0,3:id_for=5'h01; 1:id_for=5'h12; 2:id_for=5'h09; endcase
  endfunction
  function automatic [63:0] initial_word(input integer target,wordno);
    initial_word=64'h7235_568a_b40d_83f1 ^ (64'h4010_0021_0980_9431*wordno)
                 ^ (64'hc210_4092_5344_0f11*target) ^ (64'h4517_2019_97de_b113*seed);
  endfunction
  function automatic [63:0] payload(input integer src,seq,beat);
    payload=64'h6152_0381_ba21_e095 ^ (64'h529a_45d7_8771_5de3*(1+src))
            ^ (64'hde05_fa15_98c3_255d*(seq+1)) ^ (64'h49ce_3075_0619_a465*(seed+beat));
  endfunction
  function automatic [7:0] strb(input integer src,seq,beat);
    case((src+seq+beat)%4) 0:strb=8'hff; 1:strb=8'h96; 2:strb=8'h69; 3:strb=8'h3c; endcase
  endfunction
  function automatic [76:0] aw_for(input integer src,seq);
    aw_for={id_for(seq),address_for(src,seq,0),8'(length_for(src,seq)-1),3'd3,2'b01,1'b0,
            4'h3,3'(src),4'(seq),4'(src^seq),6'd0,1'b1,4'(seq)};
  endfunction
  function automatic [70:0] ar_for(input integer src,seq,input bit second);
    ar_for={id_for(seq),address_for(src,seq,!second),8'(length_for(src,seq)-1),3'd3,2'b01,1'b0,
            4'h2,3'(src),4'(src^seq),4'(seq),second,4'(seq)};
  endfunction
  function automatic [77:0] w_for(input integer src,seq,beat);
    w_for={payload(src,seq,beat),strb(src,seq,beat),beat==length_for(src,seq)-1,5'(src*7+seq+beat+seed)};
  endfunction

  reg [63:0] memory[0:NT-1][0:WORDS-1], golden[0:NT-1][0:WORDS-1];
  integer aw_issued[NS], w_issued[NS], w_beat[NS], ar_issued[NS];
  integer write_dispatch[NT], read_dispatch[NT];
  integer wr_src[NT],wr_seq[NT],wr_beat[NT],b_due[NT],rd_src[NT],rd_seq[NT],rd_beat[NT],r_due[NT];
  reg [NT-1:0] wr_active=0, b_pending=0, rd_active=0, rd_second=0;
  reg b_seen[NS][0:PER_SOURCE],r_seen[NS][0:2*PER_SOURCE];
  reg aw_seen[NS][0:PER_SOURCE-1], ar_seen[NS][0:2*PER_SOURCE];
  integer received_beat[NS][0:2*PER_SOURCE];
  integer writes=0,reads=0,write_errors=0,read_errors=0,write_beats=0,read_beats=0;
  integer aw_stalls=0,w_stalls=0,ar_stalls=0,b_stalls=0,r_stalls=0,reordered=0,overlap=0;
  integer fd;
  task automatic fail(input string reason);
    begin
      fd=$fopen("completion.json","w"); if(fd==0) $fatal(1,"cannot write completion");
      $fdisplay(fd,"{\"status\":\"fail\",\"reason\":\"%s\"}",reason); $fclose(fd);
      $fatal(1,"AXI mismatch at cycle %0d: %s",cycle,reason);
    end
  endtask

  // Drivers change only on falling edges; payloads stay fixed until their channel handshakes.
  always @(negedge clk_i) begin : drive
    integer p,q,n,target,wordno;
    reg second;
    if(active) begin
      for(p=0;p<NS;p=p+1) begin
        s_aw_valid[p]=aw_issued[p]<=PER_SOURCE;
        if(s_aw_valid[p]) s_aw[77*p+:77]=aw_for(p,aw_issued[p]);
        s_w_valid[p]=w_issued[p]<=PER_SOURCE;
        if(s_w_valid[p]) s_w[78*p+:78]=w_for(p,w_issued[p],w_beat[p]);
        s_ar_valid[p]=ar_issued[p]<(readback?2*PER_SOURCE+1:PER_SOURCE+1);
        if(s_ar_valid[p]) begin
          second=ar_issued[p]>PER_SOURCE; q=ar_issued[p]-(second?PER_SOURCE+1:0);
          s_ar[71*p+:71]=ar_for(p,q,second);
        end
        s_b_ready[p]=((cycle+p+seed)%9)<3;
        s_r_ready[p]=((cycle+2*p+seed)%11)<5;
      end
      for(target=0;target<NT;target=target+1) begin
        m_aw_ready[target]=!wr_active[target] && !b_pending[target] && ((cycle+target+seed)%7)<3;
        m_w_ready[target]=wr_active[target] && ((cycle+3*target+seed)%9)<4;
        m_ar_ready[target]=!rd_active[target] && ((cycle+2*target+seed)%8)<4;
        m_b_valid[target]=b_pending[target] && cycle>=b_due[target];
        if(m_b_valid[target]) begin
          p=wr_src[target]; q=wr_seq[target];
          m_b[15*target+:15]={3'(p),id_for(q),2'b00,5'(q^(p*5+25))};
        end
        m_r_valid[target]=rd_active[target] && cycle>=r_due[target];
        if(m_r_valid[target]) begin
          p=rd_src[target]; q=rd_seq[target]; n=rd_beat[target]; second=rd_second[target];
          wordno=word_for(p,q,!second)+n;
          m_r[80*target+:80]={3'(p),id_for(q),memory[target][wordno],2'b00,
                             n==length_for(p,q)-1,({second,4'(q)}^5'(p*3+21))};
        end
      end
    end
  end

  always @(posedge clk_i) begin : check_bus
    integer p,q,n,t,slot,j,byte_lane,wordno;
    reg second;
    reg [77:0] w;
    reg [76:0] r;
    reg [11:0] b;
    reg [63:0] data;
    reg [4:0] tag;
    if(active) begin
      cycle=cycle+1;
      if(cycle>max_cycles) fail("cycle limit");
      if (s_aw_valid!=0 && s_ar_valid!=0) overlap=overlap+1;
      for(t=0;t<NT;t=t+1) begin
        if(m_aw_valid[t] && !m_aw_ready[t]) aw_stalls=aw_stalls+1;
        if(m_ar_valid[t] && !m_ar_ready[t]) ar_stalls=ar_stalls+1;
        if(m_w_valid[t] && !m_w_ready[t]) w_stalls=w_stalls+1;
        if(m_aw_valid[t] && m_aw_ready[t]) begin
          p=m_aw[80*t+77+:3]; q=m_aw[80*t+:4];
          if(p>=NS || q>=PER_SOURCE || target_for(p,q)!=t ||
             m_aw[80*t+:80] !== {3'(p),aw_for(p,q)}) fail("write address or route");
          if(aw_seen[p][q]) fail("duplicate write dispatch");
          write_dispatch[t]=write_dispatch[t]+1; aw_seen[p][q]=1; wr_src[t]=p; wr_seq[t]=q; wr_beat[t]=0; wr_active[t]=1;
        end
        if(m_w_valid[t] && m_w_ready[t]) begin
          p=wr_src[t]; q=wr_seq[t]; n=wr_beat[t]; w=m_w[78*t+:78];
          if(!wr_active[t] || w !== w_for(p,q,n)) fail("write payload or ordering");
          wordno=word_for(p,q,0)+n;
          for(byte_lane=0;byte_lane<8;byte_lane=byte_lane+1)
            if(w[6+byte_lane]) memory[t][wordno][8*byte_lane+:8]=w[14+8*byte_lane+:8];
          write_beats=write_beats+1;
          if(w[5]) begin
            wr_active[t]=0; b_pending[t]=1;
            b_due[t]=cycle+(t==0 ? 23 : 2+(t%4));
          end else wr_beat[t]=n+1;
        end
        if(m_b_valid[t] && m_b_ready[t]) b_pending[t]=0;
        if(m_ar_valid[t] && m_ar_ready[t]) begin
          p=m_ar[74*t+71+:3]; second=m_ar[74*t+4]; q=m_ar[74*t+:4];
          if(p>=NS || q>=PER_SOURCE || target_for(p,q)!=t ||
             m_ar[74*t+:74] !== {3'(p),ar_for(p,q,second)}) fail("read address or route");
          slot=q+(second ? PER_SOURCE+1:0);
          if(ar_seen[p][slot]) fail("duplicate read dispatch");
          read_dispatch[t]=read_dispatch[t]+1; ar_seen[p][slot]=1; rd_src[t]=p; rd_seq[t]=q; rd_beat[t]=0; rd_second[t]=second;
          rd_active[t]=1; r_due[t]=cycle+(t==0 ? 27 : 2+(t%5));
        end
        if(m_r_valid[t] && m_r_ready[t]) begin
          if(m_r[80*t+5]) rd_active[t]=0;
          else begin rd_beat[t]=rd_beat[t]+1; r_due[t]=cycle+1+(t%3); end
        end
      end
      for(p=0;p<NS;p=p+1) begin
        if(s_aw_valid[p] && s_aw_ready[p]) aw_issued[p]=aw_issued[p]+1;
        if(s_ar_valid[p] && s_ar_ready[p]) ar_issued[p]=ar_issued[p]+1;
        if(s_w_valid[p] && s_w_ready[p]) begin
          if(s_w[78*p+5]) begin w_issued[p]=w_issued[p]+1; w_beat[p]=0; end
          else w_beat[p]=w_beat[p]+1;
        end
        if(s_b_valid[p] && !s_b_ready[p]) b_stalls=b_stalls+1;
        if(s_r_valid[p] && !s_r_ready[p]) r_stalls=r_stalls+1;
        if(s_b_valid[p] && s_b_ready[p]) begin
          b=s_b[12*p+:12];
          if(b[6:5]===2'b11) begin
            q=PER_SOURCE;
            if(b !== {id_for(q),2'b11,5'd0}) fail("write decode-error response");
            write_errors=write_errors+1;
          end else begin
            q=b[4:0]^5'(p*5+25);
            if(q>=PER_SOURCE || b !== {id_for(q),2'b00,5'(q^(p*5+25))} || !aw_seen[p][q])
              fail("write response payload or destination");
          end
          if(q>=w_issued[p] || b_seen[p][q]) fail("early or duplicate write response");
          for(j=0;j<q;j=j+1) if(!b_seen[p][j]) begin
            if(id_for(j)==id_for(q)) fail("write response ID ordering");
            reordered=reordered+1;
          end
          b_seen[p][q]=1; writes=writes+1;
        end
        if(s_r_valid[p] && s_r_ready[p]) begin
          r=s_r[77*p+:77];
          if(r[7:6]===2'b11) begin
            q=PER_SOURCE; slot=q;
            if(r !== {id_for(q),64'hca11_ab1e_badc_ab1e,2'b11,1'b1,5'd0}) fail("read decode-error response");
            read_errors=read_errors+1;
          end else begin
            tag=r[4:0]^5'(p*3+21); q=tag[3:0]; second=tag[4]; slot=q+(second ? PER_SOURCE+1:0);
            if(q>=PER_SOURCE || slot>=ar_issued[p] || !ar_seen[p][slot]) fail("read response destination");
            n=received_beat[p][slot]; t=target_for(p,q); data=golden[t][word_for(p,q,!second)+n];
            if(r !== {id_for(q),data,2'b00,n==length_for(p,q)-1,tag^5'(p*3+21)}) fail("read response data or sideband");
            read_beats=read_beats+1;
          end
          if(slot>=ar_issued[p] || r_seen[p][slot]) fail("early or duplicate read response");
          for(j=0;j<slot;j=j+1) if(!r_seen[p][j]) begin
            if(id_for(j>PER_SOURCE ? j-PER_SOURCE-1:j)==id_for(q)) fail("read response ID ordering");
            reordered=reordered+1;
          end
          received_beat[p][slot]=received_beat[p][slot]+1;
          if(r[5]) begin r_seen[p][slot]=1; reads=reads+1; end
        end
      end
      if(writes==NS*(PER_SOURCE+1) && reads==NS*(PER_SOURCE+1)) readback=1;
    end
  end

  initial begin : experiment
    integer p,q,t,n,j,k,wordno;
    reg [7:0] mask;
    reg [63:0] v;
    wait(period_ps>0);
    for(t=0;t<NT;t=t+1) begin write_dispatch[t]=0; read_dispatch[t]=0; end
    for(t=0;t<NT;t=t+1) for(j=0;j<WORDS;j=j+1) begin
      memory[t][j]=initial_word(t,j); golden[t][j]=initial_word(t,j);
    end
    for(p=0;p<NS;p=p+1) begin
      aw_issued[p]=0; w_issued[p]=0; w_beat[p]=0; ar_issued[p]=0;
      for(q=0;q<=2*PER_SOURCE;q=q+1) begin
        r_seen[p][q]=0; received_beat[p][q]=0; ar_seen[p][q]=0;
        if(q<=PER_SOURCE) b_seen[p][q]=0;
      end
      for(q=0;q<PER_SOURCE;q=q+1) begin
        aw_seen[p][q]=0; t=target_for(p,q);
        for(n=0;n<length_for(p,q);n=n+1) begin
          wordno=word_for(p,q,0)+n; mask=strb(p,q,n); v=payload(p,q,n);
          for(k=0;k<8;k=k+1) if(mask[k]) golden[t][wordno][8*k+:8]=v[8*k+:8];
        end
      end
    end
    repeat(7) @(negedge clk_i); rst_ni=1;
    // Arm after the monitor samples the rising edge, before the first falling-edge drive.
    repeat(3) @(posedge clk_i); active<=1;
    @(negedge clk_i); started=$time;
    if (!$test$plusargs("no_vcd")) begin $dumpfile("activity.vcd"); $dumpvars(0,tb.dut); end
    wait(reads==NS*(2*PER_SOURCE+1)); @(negedge clk_i);
    if(writes!=NS*(PER_SOURCE+1) || write_errors!=NS || read_errors!=NS || write_beats!=96 || read_beats!=192)
      fail("transaction or beat accounting");
    if(!aw_stalls || !w_stalls || !ar_stalls || !b_stalls || !r_stalls || !overlap || !reordered)
      fail("missing concurrency, backpressure or reordering");
    for(t=0;t<NT;t=t+1) if(!write_dispatch[t] || !read_dispatch[t]) fail("missing target coverage");
    for(t=0;t<NT;t=t+1) for(j=0;j<WORDS;j=j+1)
      if(memory[t][j] !== golden[t][j]) fail("written or untouched target bytes");
    fd=$fopen("completion.json","w"); if(fd==0) $fatal(1,"cannot write completion");
    $fdisplay(fd,"{\"status\":\"pass\",\"units\":144,\"unit\":\"verified_transaction\",\"duration_ps\":%0d,\"mapped_writes\":48,\"mapped_reads\":96,\"error_transactions\":12,\"write_beats\":%0d,\"read_beats\":%0d,\"reordered\":%0d,\"stall_cycles\":[%0d,%0d,%0d,%0d,%0d]}",$time-started,write_beats,read_beats,reordered,aw_stalls,w_stalls,b_stalls,ar_stalls,r_stalls);
    $fclose(fd); $finish;
  end
endmodule
