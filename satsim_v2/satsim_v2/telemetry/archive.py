"""Telemetry archive for storing and retrieving packet history."""

from collections import deque
from typing import Optional


class TelemetryArchive:
    """In-memory telemetry archive with configurable depth."""

    def __init__(self, max_packets: int = 100000):
        self._packets: deque = deque(maxlen=max_packets)
        self._by_apid: dict = {}

    def store(self, packet) -> None:
        self._packets.append(packet)
        apid = packet.apid
        if apid not in self._by_apid:
            self._by_apid[apid] = deque(maxlen=10000)
        self._by_apid[apid].append(packet)

    def get_latest(self, n: int = 100, apid: Optional[int] = None) -> list:
        if apid is not None and apid in self._by_apid:
            return list(self._by_apid[apid])[-n:]
        return list(self._packets)[-n:]

    def get_count(self, apid: Optional[int] = None) -> int:
        if apid is not None:
            return len(self._by_apid.get(apid, []))
        return len(self._packets)

    def clear(self) -> None:
        self._packets.clear()
        self._by_apid.clear()
