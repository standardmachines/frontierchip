`timescale 1ps/1ps
// Source valid/last hold through backpressure; every accepted Gzip byte has an independent oracle.
module tb;
    reg clk = 0, rstn = 1, i_tvalid = 0, i_tlast = 0, o_tready = 0;
    reg [7:0] i_tdata = 0;
    wire i_tready, o_tvalid, o_tlast;
    wire [31:0] o_tdata;
    wire [3:0] o_tkeep;
    gzip_compressor_top dut (.*);
    integer period_ps = 5000, tick = 0, packet = 0, total = 0, count = 0, fd;
    integer source_stalls = 0, sink_stalls = 0;
    time start_time;
    reg active = 0, stalled = 0;
    reg [36:0] held;
    localparam [39999:0] EXPECTED = {
        512'h1f8b08000000000004035350545256515553d7d0d4d2d6d1d5d33730343236313533b7b0b4b2b6b1b5b37770747276717573f7f0f4f2f6f1f5f30f080c0a0e09,
        464'h0d0b8f888c8a8e898d8b4f484c4a4e494d4bcfc8cccacec9cdcb2f282c2a2e292d2bafa8acaaaea9adab1f357f509b6f0f0017100fc500020000,
        512'h1f8b08000000000004031360c000d381180d9c056234a00dc468c01288d1402210a3811c2046036d408c062601311ae80762346003c468e02410a381b7408c06,
        120'hce0031183000007672138001010000,
        512'h1f8b08000000000004030de101902449922449464444444444444444446446444464464444644644646646444444446446444444644664464444444464466446,
        512'h64464444444464664644646666664644444464466446444464464444644644444444444444444444444444444444444464664664464444444444444444446446,
        512'h4444644644b8bb47b8bbbbbbbbbbbbbbbb47b847200a28774cc8581c01d887f61fcaee442d5c2c1ccc8527265cddbff5e28ead45fde04369b6ab1f02672197e0,
        512'hdd7765bf3ded53b95aeffd36e15ededee5356c4bb9f2d71fdf65be8d146cefb57e7e8bbe6e1bcf9bf3d0af5dd426f4a15619512c4ff59977afdddb37dbec5f76,
        512'habbf3f022a268105379f040d54e529c150fa392b5572a94f11a3bf002109c7aa825fdf714479dbb71afea816dd8b9e5bfe9204b5cafaeccc8806ce3295afad23,
        512'h2735edd3e7a0df01519217aa5d6f10dd860c44df7ce135a08fb6913bbede511e626a3679ff4260876437f93e404a9593ffbef9444a72f8e3e5ae7a8f7eb8ffa4,
        512'hff56f9c06a57ac52f28bf90bf547f4ba992976b2e6ad3bdebc06cd0a10ce62830f09ddbb6e5c2a6e9bb75a53e63fcb452666c1f71518d406cd4387d27be506df,
        512'hf3677e3f9e968aaab3b5955f148e4f6e630a3137b742870ae67cb713517a9a2635e537bdf9d78601175297c65c17a5e9da1ef2df4bf277346b7882410a36d085,
        512'h4312f1bd7eeb87f775a01c807d82e1c16182bd5d71b424d5ac244f3b3ed8252148506885d5327525ee8e5be5bda2ce03658e0fe34f84ea4d35b74672c7afcf3f,
        512'hf93f674acdd6ee2aaf51faea2ee15ccba89a156e127be57654daca46bbb6b32e1790f1af8162b77dd7cb122b5add9af121194a7c6e86641d15d7ed3a47bfd90b,
        512'hd65bb7f3bbc20a62bb4567623968bac2675af16370f47e2ac7a53675cdff0eba8c1a69b71d26c399425eacc29e6e0e8e84f8f2a6364b12bb21cbab9624f6dd15,
        512'h859c30958133afa45cfcb226bce1019f79df13fe0483f9b1e61fcdd03db96764588cf532f55e7f59ae510de671bfe5cff0a468c7a28507aa1581bd5466d9f5ed,
        512'h82158763de7ecc0307161bf6b9bbb1cd0236e792c7f495b486b2fd04e50dd357eaca030f7c5839b8dfd7fec9c49235f93a53ac104372577eb1ca3c504413c30d,
        512'h31f52eaf99c45241a117a6cff23544acfafaab4ff8d13297775672b8833e098b637e5dd116d2ef898f2fecb440c488076ed98e33877a365fe50b9654dfffbc72,
        512'h8e876133c815f43ef6dd87923ae1fd94c4ad73eb4fbb846b205ed22b777fa973aba2f1f69d5d240fcde9cb4b48fb05dc0716a128d09a30542a62f1051bc5eb7c,
        512'h50bb52f5b137b6f01ad024e4dfbf20569d669473963f60e34dcfc698339ba11be4f0719867d176b8d1cc59aa26593d484dc2c3bb9862ed02fbff876fee46dd00,
        512'h60aaf8e13db77b17527bf6b9b57b5454ba9cda9736a86342b2021ba876195c8b90f0d6e13b3bfff624e7f41c153f78808a49d0c21d44d1ee19606d556fe6a437,
        512'h10ff33d0ba286d26cfaaa139c1e8bf3937afc6f8407edc4a29ef9b654db4c9a4df67a3172f653fefbdba1b64717e545aae247b8dfd9cea24f64b322c98da7e9c,
        512'h442a623ce02c4318c5d07ef84ea70ede0f755a12acb1492931cbb3f71d66d3df8a2e5402875b1174395edf167f97dfabb1afc2c6bc10dac184745fd552317a52,
        512'h87beb4a3f777c7069faa89b69b9edcbac4cdd8d1cfa6466c2ce091c0557df4fd6b364a89953a6f716552ad2349502c328e2cfc3dc64ff409f4618a4bc59b68de,
        512'hd53c36d9ca19b6275077d3e73e51a65a4f3ecfea583f5024f3564c4535b1c69915c8e415d85d28efba315dad65e05973c6bf75ffa7913de778fc56cd444d73f1,
        512'hcba1470a921a2c1cae0609dc1449e80f73f577215be0650aaeeeae8eb25269cd39e70b96e73cbebd7ac40dbeee81b79389eed5095077fd3f9ec49a7b794b05f6,
        512'hc124a4d1bfe4c583cc19d4149a6aa6e65ceab99ff8db85fcbe79b4fac7b67bb3ead5fd39afa11fbeb7c3cb58642cd64d31425a6c997f84e6fd97109a9ce3d594,
        512'hb37a5b766c3cc6ef32044c8deba6f82ecf475aec809302c37a396cff1c91925c2b6d1ff2316ea69b78372e6568f187fe1becda0a59e7db9a7e7e5169ee6b65ea,
        512'h3e585af4de45d0eaf95bf77e5b6a87f3f376b3acc55f558408d69aa6e5c9e88ae1b4c7b60729856c33842b6fbc7141a693ba9e0c15d1096edd4225ad9b746a37,
        512'h7366fc976b952da956c8441647cf04353eef6355f487b58d1284c81aa96376526b8be23954b8f66b54d54464a0c477ebdc1bdbc2fcbe99f373b3529712d8536d,
        512'he9b59726cb64da13239d5b7376fe66e88b8ba6653cfc2dfa317982e7ceb85c8f84bcd17d9f25ada0db92e0a8373ef2a5e713a5c0329546a53671fc6cde5963b2,
        512'h6f9e3d985fb9c2a4a2f7fab74e7de478f8cdabce6b8fb7446e9570d6ca5adf7cc35f56c82d4662324a608f2e65acce9adc72eefa6cefa035b526093159fc3130,
        512'h24b7e7bdfa6527a4d05fb0efb6fdbda9eac68b35d75626ccd94a025cccc41c24a553391a268b9f3d93248efe3587b9d50f8b89f6e4e7dce5ca95ee6b670c4d9d,
        512'h1b6da7ff6173606379a4f08331f5e5254ea6b5f195e038cd9239456dd3c2b39dec80e9a503b1ce27630034294c8bd5fc80f4f453c6fbd1fb675d2e4cd06f3e37,
        512'h06880bf53e63c97528efa60082b0e2da588ebb97e295b45933ce69b52d3f0f0fd5c992bcf6e9dfb39c2af6e651876bcb19badee63e61d579a11f3243c5ee1ec1,
        512'h90890151546fd7b0cf75dc9e82b39284a68339a6d5e891085e3f7b6d79cfedd4f77c08d2c380f7195506ab12354b72d7de8696ff9fcb2a1ae869b8f0a5625b81,
        512'hf1ed003e22c9b555b7ed463dc399be2757e39e44fb7f16fcd08aee5293eb9980ddd64d8e7c4f4ac4859bcf50e27babe71ba11cc572b89a8f3e7d224c24d1c0a4,
        512'hdb6917260bd0f7521cb12a7f1cc26e177a78afe7dece0b7cf7ce43ccdb4e6b50764ef8f723d5627f3b63de1b45d2ca9e95d83c00d6c2e94cfab9b095cbafc675,
        512'h7f4f3a447f25cd2d1a3a56d90590e20bb37687983d7dde44f70604f8526caef9b9eb7b83fa161be3e3cd1fdfeeb6cdf265feb4c8fd1b01bac92eef3ae7ea361b,
        512'ha9dfd0f84b51a042391da6437bf4fdcb58820afee6fd95970f85967a72825bc7e2f4daf32ec969e91928775c746594df7df56aff17cc59cb5921dd6fd5b1e8a2,
        512'h76677a5ba2625598379db1dc08017fcabec7a96ee675735999c3fbf84e073bf90c55953d76aedffd9314deef096fd5b28a6f4909633efdf9a66b86c3d92a1917,
        512'he349094f8c70af3dbec7e37afccf0ca7e2836af85af935b4fcb390bd50c04c88bc18ad232a5ad7e5aa479de48b0f97f1174c3e3a3ec697cd24922bc3de6bba7a,
        512'h64ad332bf84e59be346bcee8af32a480546512d62617f253e436479cdb57fcd3b9552fd636b511b05518b3e9f0d7d8569db840d6bea3cc6e09874a069d8e9bef,
        512'h8fbf15f73f265d6389398e378dd37df463eaeb95c75ad5147667c50e367957c3178dc17cb7bada1d6e7acf042203b9168522760e43f3fac7ee19db0f965947fe,
        512'h04373a6d3d1232567f5236b35543514e650dd82f54855dbfee07c9db1fa740aef0bafdc559994b2a271a8f9c1f3470bbeab57d94587e36db2ebe5fa7282a71f7,
        512'hd0aa466c501f0b94d6ce7e71bf5403d2989a1247951a734855645a8b1f5afc99eb20165f7aedf351cad07e6988e6f5561b336b8ddabfb998188c50fd1b94f22a,
        512'habc68546029ff83bd71b46bb0155f1cf3324bcfdfa2cde0cb4b6f9549b4fa4673de4b108c6317e8212f2406e0c0e07965fef8ef65e177afecaf875ae69e25f7d,
        512'h873d7865c0eb63068b6a008ebb23d9dfd0eea6d833b3945f3db1333a7b14cbe8cd4ab70597f9ae27651eb067267b3d493fac659e5f8fcea8a1d1a63dd75ca1e3,
        512'hf64961ca777e70e5c638cc4eeb7392a32725cf59716bc840fd0a191e9bff02c601955d97c7a86c790bfd1aa6d2dd1e69a93295b9b65e1e3af792fd706ed96c19,
        512'h9de3bdc00af870aa48a3db55fdd807ad22e9991751114593fd5570e30217c1e0525e242f19b2592f07c0ea7515fd686a797df88d0cfe17b784fa6ec57ec11a93,
        512'h36b6e2f800f62924fbd9596449c6b6f74cb25c0c071df2f7fab9a1e52667a432576f39b920c5bb966324233eca53d78735c38d66aac7fecb598f6f9dbbaeaab3,
        512'hf33ad5cf5f31eab5c2e0d3c724a1ce97d3f4d78f26fbc591452ff8db0c1b38a84ac067dd7596d7fd4610473ee26d488bb4f9c2b5e45c441bbe78e5f9928c62c5,
        512'h148760255be859b967221b0b93c184879d67156a88c8c18fce7ae744d72a36d087c69f8d52edc3042822a026a7d98050e76285325dec1eef7961fe383b24b8c0,
        512'hdcba04ad8112bdb35960fe31a78e6bc89832fec64648d63127281d7af30fafb268b06b18ce6ce9f25855cb8bd63b288d0657f40ed436e86c92dc2c7cdf97ce60,
        512'hdb289f92b818529855bd256d0919afb6bc699e00766a53c4d5efab39ec5db935ff8ba107661ac364bf5903e259b72ad9cd16fdcf5eb12dbc127d18ab94acedd5,
        512'hd7f8d4ade4bb7f13e4a95993947b3fac7568d7ae722334d954464b267433a00b5ffe792ef840084d7c97e3e1a551f0ed362caae2f37c6c54aa7883baff5ce0f1,
        512'hbccc9737ed63f43267216818bd4503487af45af06fa5c473cbd7758ae6248df5f808f5918866eb41ed0acbdf367b806eb92cd6881f72e8da97cb26824e621735,
        512'h2cb87f338551c2b8b78fc84f43fa19e5ddd55625d3c75b3bd2eb5aff7282c5635d5aeef5727f4d5a9cefbb4ecf869a259f65e5b529acf8afe15d1ce96ce0e3df,
        512'hb7168d50bc9c6dfb232dc26a8b2ff131578c086e707351df001e6b71bf79b5c97c3532cf51f4294fba54c9ffa21a850d63694b9bafc0b65d03c04a37c3275ba6,
        512'h0a6faffb0c418ce107047396fbcc4a6a520b26cea8a7a4a6cf9742b5f3c43f2708b26fc8cc3f6e4b6b3e1401180d95fa66bdf3600c770aa1fe1b01e5304bee6c,
        512'hf705add5279e75fc1a1c7ec9ad47305a2dab4bdf5e07353d71edabb3c388a76ee326c7cd33196da1b71b2ef38e3ce1d58d53758d3b0c68fddcd8c6cb29aab328,
        512'h41199dbaff7fdee9de8ac0f223755f429058462ce4966a769115768ae10f3a5ebda732c2b630395da3fa267713aba0d8880dd4e05cde15e17cd9b84edcc17624,
        512'hf77a3661b8e262ec834b5cf66f3a273cba5264f4fccf87e8647a880615a65d188c6afad68cd9c30f3debaf3f4f24136c9b8a12cb0e6feedfbefabd5f9f55cd64,
        512'ha8c0e2fe266eba47a10931787bf1239a9c6aaccb848f48a4a2e9b58c2eb706aaedf3e808bce78d8bae57f44adb823ef4cfbed0bc6741b8980e94e376e87db1bc,
        512'hddce3bf6cb5d0f1435f8914e80a5001175d2ec56f5edded6d6219b83af88093ed9472673a36c884a122f4ddcac96fd36647323ae7b9439f72dcfbc01abec65d0,
        512'hb02c4a14c21d531b9866505233b627c42f53867ebbb82b7d8680da304707d41f74c6a253a46f2f1b0fa7dec97218807ebe346cf19afcec3036f74f7b598f9a91,
        512'hd01ec77047fa25bba921b4496ca66ed113603e9b7e96de8253278e5156f60e2eaed206be62f0e05217e03f75dda425bab9a2e4fe5d46d7819484a88643421afb,
        512'h821962f5d9d15c83c02be19e481ace526481ff8dd8670b91178cd9f39b4efa66874cba036e4feebc1cf8618cf57f7b77bf5410a321fed14d8f4be3eb55e6bdc6,
        512'hfd231dbd57dc2a98dfc4a72afc53a9a886bd6b91884a3a38b5d13ab34edf6db87166f017bf4562819309b37faada4c4b76fe3a6b59a3feed42beb4878fe5b9ee,
        512'h9a7c409557c8d725edbd3089fde2da9ad0a8bfe93ecbedfcccd2a78429fb61e4e0d4ab4a5105e14ab668f96c6bb2f8cbb9c6a2d61ca7ab333a242bce33011191,
        512'hfbca1cbdf184863719572909ded59a58faf26bcfa294b87e15806cf27ffe1fa2d6c2262ea9f7b0858b341f83a9c24c5580e263e7ef96d1fb628fe7625e5a5c5c,
        512'h902ebaef82d0d3c93894ded9c8f26d7a69a3744fd805e2b4b34a4a0f3c4a3cead67a75f6dd43410bad8167d39b66f5c49b94561029c1b832ad6b2dd7ac4c3924,
        512'hb945cdd2d0357b1c60b99debcf6674f60201f1c0f399e588fe58c0515efef014af6528c50619a98e126fc8adb5ae2d1d9d7a271f8c70efd59cd17d68ea5dca76,
        512'h93dbb981bb13f08fd8eaa80e6d8431c43685c49fed3313148a904c6abeb13227223dfc2f71cdc203f0ca840b5cbadd4a7af34a9e339a824897335f28ee66f7e3,
        512'h4fdeab985daf901c7bd3ec7495a70d5072a3aa28d0f7b6e519c1c89acd1d94055d4387dfe01ba665f67d7a60c5e159ebe34f7ce6c58f1b200f7a6eb7bdc67af8,
        512'h880e88f56c1005a4972bff2a3cb04864dbf9bdfe97df964303ef27bf1cef50565fb7e2bbd1cce62e82307ab729f99759e166497fba4b138c5e6cd06912704f42,
        512'ha183b85f7185e33ae5abc85d9925966faf0d25fcfa3b8293f818d2c58fc4babf5adb14e49a0e25cb3bbd5a59548cb7d8a100bb34833362b392325b6e7cc5f21a,
        512'h263ed8c472d72e5d467f1769472f8893583459cff07c304f96d4d88db0335d4aaa34a5fcf92efc6ca4fd0b43e319e26a22ace08e97c4dce34fa4ba66fbff6aa9,
        504'hf75e3e9f77e5651794ece9ae0d2c0d7893cc2d5ac1284d504b2d5a041a38ccbbb8bebdfc90cf5f981846cfbcf1e383e66589fdc446c209b730791200120000
    };

    initial begin
        if (!$value$plusargs("period_ps=%d",period_ps)) period_ps=5000;
        if (period_ps<2) $fatal(1,"bad clock period");
        forever begin #(period_ps/2) clk=1; #(period_ps-period_ps/2) clk=0; end
    end

    task automatic finish_run(input string state, input string reason);
        begin
            fd=$fopen("completion.json","w");
            if (!fd) $fatal(1,"cannot write completion record");
            $fdisplay(fd,"{\"status\":\"%s\",\"reason\":\"%s\",\"units\":%0d,\"members\":%0d,\"encoded_bytes\":%0d,\"duration_ps\":%0d}",state,reason,total,packet,count,$time-start_time);
            $fclose(fd); $finish;
        end
    endtask

    function automatic integer packet_size(input integer p);
        case (p)
            0: packet_size=512;
            1: packet_size=257;
            2: packet_size=4608;
            default: packet_size=0;
        endcase
    endfunction

    // The seed and packet byte formulas are also implemented in the software checker.
    function automatic [31:0] advance(input [31:0] x);
        reg [31:0] y;
        begin y=x^(x<<13); y=y^(y>>17); advance=y^(y<<5); end
    endfunction

    always @(negedge clk) begin
        if (active) begin
            tick=tick+1;
            o_tready=((tick%11)!=3) && ((tick%11)!=4) && ((tick%17)!=5);
        end
    end

    // On an accepted final beat the low valid lanes finish exactly one independent member.
    always @(posedge clk) if (active) begin : receive
        integer lane, amount;
        if (tick>30000) finish_run("fail","compression timeout");
        if (stalled && (o_tvalid !== 1 || {o_tlast,o_tkeep,o_tdata} !== held))
            finish_run("fail","output changed under backpressure");
        stalled=(o_tvalid===1 && o_tready===0);
        if (stalled) begin held={o_tlast,o_tkeep,o_tdata}; sink_stalls=sink_stalls+1; end
        if (o_tvalid===1 && o_tready===1) begin
            case (o_tkeep)
                4'b0001: amount=1; 4'b0011: amount=2; 4'b0111: amount=3; 4'b1111: amount=4;
                default: begin amount=0; finish_run("fail","illegal lane mask"); end
            endcase
            if (o_tlast!==1 && (o_tlast!==0 || amount!=4)) finish_run("fail","partial nonfinal beat");
            for(lane=0;lane<amount;lane=lane+1) begin
                if ((^o_tdata[lane*8+:8]) === 1'bx) finish_run("fail","unknown encoded byte");
                if (count>=5000 || o_tdata[lane*8+:8] !== EXPECTED[(5000-1-count)*8+:8]) finish_run("fail","incorrect encoded byte");
                count=count+1;
            end
            if (o_tlast) begin
                if ((packet==0 && count!=122) || (packet==1 && count!=201) || (packet==2 && count!=5000)) finish_run("fail","incorrect member boundary");
                total=total+packet_size(packet); packet=packet+1;
                if(packet==3) begin
                    if(sink_stalls==0) finish_run("fail","missing sink backpressure");
                    finish_run("pass","");
                end
            end
        end
    end

    initial begin : send
        integer p,n;
        reg [31:0] random_state;
        repeat(2) @(negedge clk); rstn=0;
        repeat(8) @(negedge clk); rstn=1;
        repeat(2) @(negedge clk); start_time=$time; active=1;
        $dumpfile("activity.vcd"); $dumpvars(0,tb.dut);
        for(p=0;p<3;p=p+1) begin
            random_state=32'hc94d2a17;
            for(n=0;n<packet_size(p);n=n+1) begin
                if(n%37==11) begin i_tvalid=0; @(negedge clk); end
                random_state=advance(random_state);
                case(p)
                    0: i_tdata=8'h20+(n%96);
                    1: i_tdata=(n%19==0)?random_state[7:0]:8'h00;
                    2: i_tdata=random_state[7:0];
                endcase
                i_tvalid=1; i_tlast=(n==packet_size(p)-1);
                @(posedge clk);
                while(i_tready!==1) begin source_stalls=source_stalls+1; @(posedge clk); end
                @(negedge clk);
            end
        end
        i_tvalid=0; i_tlast=0;
    end
endmodule
