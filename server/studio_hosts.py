"""Studio's local Wav2Lip roster. The browser only submits public identifiers."""
from pathlib import Path

from avatars.studio_samples import SAMPLES, SAMPLE_IDS

AVATARS = Path('data/avatars')
# A directory must be explicitly listed here before Studio will load it.
HOSTS = {
    'wav2lip256_avatar1': ('Minh Anh', 'hn-leyen', 'V11 · Có cử chỉ'),
    'studio_ha': ('Thu Hà', 'hcm-diemmy', 'Đồng bộ khẩu hình'),
    'studio_nam': ('Hoàng Nam', 'hn-namkhanh', 'Đồng bộ khẩu hình'),
}
VOICES = {
    'hn-leyen': 'Lê Yến · Nữ miền Bắc',
    'hue-maingoc': 'Mai Ngọc · Nữ miền Trung',
    'hcm-diemmy': 'Diễm My · Nữ miền Nam',
    'hn-namkhanh': 'Nam Khánh · Nam miền Bắc',
    'hue-baoquoc': 'Bảo Quốc · Nam miền Trung',
    'hcm-minhquan': 'Minh Quân · Nam miền Nam',
}
SPEEDS = (.8, .9, 1., 1.1, 1.2)


def installed(key):
    if key in SAMPLE_IDS:
        return all((SAMPLES / f'{key}.{ext}').is_file() for ext in ('mp4', 'json', 'jpg'))
    root = AVATARS / key
    return all((root / part).is_file() for part in
               ('full_imgs/00000000.png', 'face_imgs/00000000.png', 'coords.pkl'))


def catalog(opt):
    profiles = []
    if opt.avatar_id in HOSTS and getattr(opt, 'tts', None) == 'vietteltts' and opt.model == 'wav2lip':
        for key, (name, voice, detail) in HOSTS.items():
            if installed(key):
                profiles.append(dict(id=key, name=name, voice=voice, detail=detail))
    return dict(hosts=profiles, voices=VOICES, speeds=SPEEDS, default=opt.avatar_id)


def voice_settings(data):
    if not isinstance(data, dict):
        raise ValueError('invalid_voice')
    voice, speed = data.get('voice'), data.get('speed')
    if not isinstance(voice, str) or voice not in VOICES or type(speed) not in (float, int) or speed not in SPEEDS:
        raise ValueError('invalid_voice')
    return voice, float(speed)


def fallback_enabled(data):
    enabled = data.get('fallback', False)
    if type(enabled) is not bool:
        raise ValueError('invalid_fallback')
    return enabled


def offer_settings(opt, body):
    # Keep non-Studio parameters (paths, arbitrary reference files, etc.) out
    # of the session builder. Older clients send just SDP and type.
    if not isinstance(body, dict) or body.keys() - {'sdp', 'type', 'presenter'}:
        raise ValueError('invalid_offer')
    if 'presenter' not in body:
        return {}
    choice = body['presenter']
    voice, speed = voice_settings(choice)
    if set(choice) - {'host', 'voice', 'speed', 'fallback'} or choice.get('host') not in [h['id'] for h in catalog(opt)['hosts']]:
        raise ValueError('invalid_host')
    return dict(avatar=choice['host'], refaudio=voice, voice_speed=speed, edge_fallback=fallback_enabled(choice))
