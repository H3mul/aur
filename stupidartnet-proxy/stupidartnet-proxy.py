#!/usr/bin/python
"""Art-Net hold-last-look proxy: receive DMX on UDP 6454, re-send it at a steady rate to a node.

Configured via STUPIDARTNET_* environment variables (see stupidartnet-proxy.env).
"""
import os
import signal
import sys
import threading

from stupidArtnet import StupidArtnet, StupidArtnetServer

P = "STUPIDARTNET_"


def env(name, default=None, cast=str):
    v = os.environ.get(P + name, "").strip()
    if not v:
        if default is None:
            sys.exit(f"error: {P}{name} is required (set it in ~/.config/stupidartnet-proxy/stupidartnet-proxy.env)")
        return default
    if cast is bool:
        return v.lower() in ("1", "true", "yes", "on")
    try:
        return cast(v)
    except ValueError:
        sys.exit(f"error: {P}{name}={v!r} is not a valid {cast.__name__}")


def main():
    # required
    target_ip = env("TARGET_IP")
    # optional, strong defaults
    universe = env("UNIVERSE", 0, int)
    packet_size = env("PACKET_SIZE", 512, int)
    fps = env("FPS", 40, int)
    even = env("EVEN_PACKET_SIZE", True, bool)
    broadcast = env("BROADCAST", False, bool)
    artsync = env("ARTSYNC", False, bool)
    port = env("PORT", 6454, int)
    listen_port = env("LISTEN_PORT", 6454, int)
    src_ip = os.environ.get(P + "SOURCE_IP", "").strip()
    src_port = env("SOURCE_PORT", 0, int)

    sender = StupidArtnet(target_ip, universe, packet_size, fps, even, broadcast,
                          (src_ip, src_port) if src_ip else None, artsync, port)

    def on_dmx(data):
        # pad/truncate so a differently sized source frame is never silently dropped by sender.set()
        sender.set(bytearray(data[:sender.packet_size]).ljust(sender.packet_size, b"\0"))

    server = StupidArtnetServer(listen_port)
    server.register_listener(universe=universe, callback_function=on_dmx)

    stop = threading.Event()
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: stop.set())

    print(f"stupidartnet-proxy: :{listen_port} u{universe} -> {target_ip}:{port} "
          f"({sender.packet_size}ch @ {fps}Hz)", flush=True)
    # Own loop instead of sender.start(), which spawns a new thread per frame.
    # Event.wait gives a steady period and returns immediately on shutdown.
    period = 1.0 / fps
    while not stop.wait(period):
        sender.show()  # ponytail: wait-then-send drifts by send time; fine at 40Hz
    server.close()
    sender.close()


if __name__ == "__main__":
    main()
