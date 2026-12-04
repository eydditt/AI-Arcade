import hmac
from fastapi import Header, HTTPException
from shared.arcade import setting

def owner(x_internal_secret: str = Header(''), x_player_id: str = Header('')):
    if not hmac.compare_digest(x_internal_secret, setting('INTERNAL_SECRET')) or not x_player_id:
        raise HTTPException(403, 'Gateway authentication required')
    return x_player_id
