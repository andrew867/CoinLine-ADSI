"""Summarize observed SIP and PCMU from a private classic-PCAP capture."""

from collections import Counter
import hashlib
import ipaddress
import struct


def review(path, gateway):
    raw = path.read_bytes()
    assert raw[:4] == b'\xd4\xc3\xb2\xa1'
    offset = 24
    signaling, rtp = [], []
    rtcp = Counter()
    while offset < len(raw):
        seconds, micros, size, original = struct.unpack_from('<IIII', raw, offset)
        offset += 16
        frame = raw[offset:offset+size]
        offset += size
        assert size == original and len(frame) == size
        ip_offset = 14
        udp = ip_offset + 4 * (frame[ip_offset] & 15)
        source, destination, length = struct.unpack_from('!HHH', frame, udp)
        payload = frame[udp+8:udp+length]
        origin = str(ipaddress.ip_address(frame[26:30]))
        direction = 'downlink' if origin == gateway else 'uplink'
        if 5060 in (source, destination):
            text = payload.decode('utf-8')
            first = text.split('\r\n', 1)[0]
            row = {'timestamp_us': seconds * 1000000 + micros, 'direction': direction, 'first_line': first}
            if '\r\n\r\n' in text and '\nm=audio ' in text:
                row['sdp'] = [line for line in text.split('\r\n') if line.startswith(('c=', 'm=audio ', 'a=rtpmap:0 '))]
            signaling.append(row)
        else:
            assert len(payload) >= 12 and payload[0] >> 6 == 2
            if 192 <= payload[1] <= 223:
                rtcp[direction] += 1
                continue
            header = 12 + 4 * (payload[0] & 15)
            if payload[0] & 16:
                header += 4 + 4 * struct.unpack_from('!H', payload, header+2)[0]
            size = len(payload) - header
            if payload[0] & 32:
                size -= payload[-1]
            sequence = struct.unpack_from('!H', payload, 2)[0]
            rtp.append({'direction': direction, 'sequence': sequence, 'payload_type': payload[1] & 127,
                        'samples': size, 'timestamp_us': seconds * 1000000 + micros})
    result = {'capture_sha256': hashlib.sha256(raw).hexdigest(), 'signaling': signaling,
              'rtp': {}, 'rtcp_packets': dict(rtcp)}
    for direction in ('downlink', 'uplink'):
        packets = [p for p in rtp if p['direction'] == direction]
        gaps = [b['timestamp_us']-a['timestamp_us'] for a, b in zip(packets, packets[1:])]
        discontinuities = sum((b['sequence']-a['sequence']) % 65536 != 1 for a, b in zip(packets, packets[1:]))
        result['rtp'][direction] = {'packets': len(packets), 'payload_types': dict(Counter(p['payload_type'] for p in packets)),
                                    'payload_samples': dict(Counter(p['samples'] for p in packets)),
                                    'sequence_discontinuities': discontinuities, 'maximum_gap_us': max(gaps, default=None)}
        assert len(packets) >= 100 and all(p['payload_type'] == 0 and p['samples'] == 160 for p in packets)
        assert discontinuities == 0
    observed = {'answer': any(s['direction'] == 'downlink' and s['first_line'].startswith('SIP/2.0 200') for s in signaling),
                'ack': any(s['direction'] == 'uplink' and s['first_line'].startswith('ACK ') for s in signaling),
                'caller_bye': any(s['direction'] == 'uplink' and s['first_line'].startswith('BYE ') for s in signaling),
                'server_bye': any(s['direction'] == 'downlink' and s['first_line'].startswith('BYE ') for s in signaling),
                'register': any(s['first_line'].startswith('REGISTER ') for s in signaling)}
    result['observed_signaling'] = observed
    assert observed['answer'] and observed['ack'] and observed['caller_bye']
    assert not observed['server_bye'] and not observed['register']
    assert any('a=rtpmap:0 PCMU/8000' in s.get('sdp', []) for s in signaling)
    result['complete'] = True
    return result
