from shop import util
from shop.coupons import redeem

HANDLERS = {
    "total": lambda body: str(util.calc_total(body["lines"])),
    "coupon": lambda body: str(redeem(body["amount"], body["percent"], body.get("cap"))),
}


def handle(kind, body):
    return HANDLERS[kind](body)
