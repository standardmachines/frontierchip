"""Read the NVIDIA register metadata and source workload configurations."""


def project(source, name):
    return (source / name).read_text()
