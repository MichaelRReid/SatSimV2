"""CCSDS Space Packet implementation."""

import struct
from typing import Optional


class CCSDSPacket:
    """CCSDS Space Packet with primary and secondary headers."""

    def __init__(self, apid: int, packet_type: int = 0, seq_count: int = 0,
                 time_code: float = 0.0, data: bytes = b''):
        self.version = 0
        self.packet_type = packet_type  # 0=TM, 1=TC
        self.sec_hdr_flag = 1
        self.apid = apid & 0x7FF
        self.seq_flags = 3  # standalone
        self.seq_count = seq_count & 0x3FFF
        self.time_code = time_code
        self.data = data

    @property
    def data_length(self) -> int:
        return len(self.data) + 6 - 1  # secondary header (6 bytes) + data - 1

    def to_bytes(self) -> bytes:
        word0 = (self.version << 13) | (self.packet_type << 12) | (self.sec_hdr_flag << 11) | self.apid
        word1 = (self.seq_flags << 14) | self.seq_count
        header = struct.pack('>HHH', word0, word1, self.data_length)
        time_bytes = struct.pack('>d', self.time_code)[:6]
        return header + time_bytes + self.data

    @classmethod
    def from_bytes(cls, raw: bytes) -> 'CCSDSPacket':
        word0, word1, data_len = struct.unpack('>HHH', raw[:6])
        apid = word0 & 0x7FF
        packet_type = (word0 >> 12) & 1
        seq_count = word1 & 0x3FFF
        time_bytes = raw[6:12] + b'\x00\x00'
        time_code = struct.unpack('>d', time_bytes)[0]
        data = raw[12:]
        pkt = cls(apid=apid, packet_type=packet_type, seq_count=seq_count,
                  time_code=time_code, data=data)
        return pkt

    def __repr__(self):
        return (f"CCSDSPacket(apid={self.apid}, type={'TC' if self.packet_type else 'TM'}, "
                f"seq={self.seq_count}, data_len={len(self.data)})")
