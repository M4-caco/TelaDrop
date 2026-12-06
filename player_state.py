"""Player state shared by local controls and the phone controller."""
import time


def seek_player(player, seconds, relative=False, now=None):
    mp = player['mp']
    if not mp.is_seekable():
        raise ValueError('Esta fonte não permite saltar no vídeo.')
    now = time.monotonic() if now is None else now
    current = max(0, mp.get_time())
    if relative and now < player.get('seek_pending_until', 0):
        current = player.get('seek_target', current)
    target = int(seconds * 1000) + (current if relative else 0)
    target = max(0, min(target, max(0, mp.get_length() - 1)))
    mp.set_time(target)
    player.update(seek_target=target, seek_pending_until=now + 1.25)
    if relative:
        direction = 1 if seconds > 0 else -1
        total = player.get('jump_total', 0) if now < player.get('jump_until', 0) and player.get('jump_direction') == direction else 0
        player.update(jump_total=total + seconds, jump_direction=direction, jump_until=now + 1.1)
    else:
        player.update(jump_total=0, jump_until=0)
    return target


def is_live(player):
    """No duration is an unknown state, never evidence of a live broadcast."""
    if player.get('backend') == 'web':
        return getattr(player['mp'], 'status', {}).get('is_live') is True
    return player.get('is_live') is True


def controls_state(player, qualities, audio_active=True, now=None):
    now = time.monotonic() if now is None else now
    mp = player['mp']
    return dict(qualities, title=player.get('title', 'Vídeo'),
                playing=bool(mp.is_playing()), seekable=bool(mp.is_seekable()),
                time=max(0, mp.get_time()) / 1000, duration=max(0, mp.get_length()) / 1000,
                volume=player['volume'], audio_active=audio_active, rate=player['rate'],
                is_live=is_live(player),
                jump_total=player.get('jump_total', 0) if now < player.get('jump_until', 0) else 0)

