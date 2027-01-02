"""Windows Phase 1 P0 capture, restricted to the local IEC 104 probe socket."""

import ctypes as ct
import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class _Filter(ct.Structure):
    _fields_ = [("length", ct.c_uint), ("instructions", ct.c_void_p)]


@contextmanager
def capture_probe(path: Path, port: int) -> Iterator[None]:
    if os.name != "nt":
        raise RuntimeError("the short loopback probe requires Windows Npcap")
    if path.exists():
        raise FileExistsError(path)
    dll = Path(os.environ["SYSTEMROOT"]) / "System32" / "Npcap" / "wpcap.dll"
    lib = ct.CDLL(str(dll))
    pointer = ct.c_void_p
    lib.pcap_open_live.restype = pointer
    lib.pcap_dump_open.restype = pointer
    lib.pcap_geterr.restype = ct.c_char_p
    error = ct.create_string_buffer(256)
    handle = pointer(lib.pcap_open_live(rb"\Device\NPF_Loopback", 65535, 0, 25, error))
    if not handle:
        raise RuntimeError(error.value.decode(errors="replace"))
    try:
        program = _Filter()
        expression = f"ip and tcp and src host 127.0.0.1 and dst host 127.0.0.1 and port {port}"
        if lib.pcap_compile(handle, ct.byref(program), expression.encode(), 1, -1):
            raise RuntimeError(lib.pcap_geterr(handle))
        try:
            if lib.pcap_setfilter(handle, ct.byref(program)):
                raise RuntimeError(lib.pcap_geterr(handle))
        finally:
            lib.pcap_freecode(ct.byref(program))
        if lib.pcap_setnonblock(handle, 1, error):
            raise RuntimeError(error.value)
        sink = pointer(lib.pcap_dump_open(handle, os.fsencode(path)))
        if not sink:
            raise RuntimeError(lib.pcap_geterr(handle))
        stop = threading.Event()
        failures = []

        def drain() -> None:
            while True:
                count = lib.pcap_dispatch(handle, -1, lib.pcap_dump, sink)
                if count < 0:
                    failures.append(lib.pcap_geterr(handle))
                    return
                if count == 0:
                    if stop.is_set():
                        return
                    stop.wait(0.01)

        worker = threading.Thread(target=drain)
        worker.start()
        try:
            yield
        finally:
            stop.set()
            worker.join()
            flushed = lib.pcap_dump_flush(sink)
            lib.pcap_dump_close(sink)
            if failures or flushed:
                raise RuntimeError(f"P0 capture failed: {failures}")
    finally:
        lib.pcap_close(handle)
