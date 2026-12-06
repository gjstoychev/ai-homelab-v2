from shop.util import calc_total, to_money


def receipt(lines):
    out = [f"{q} x {to_money(p)}" for q, p in lines]
    out.append(f"TOTAL {calc_total(lines)}")
    return "\n".join(out)
