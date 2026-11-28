def net(events):
    seen=set()
    total=0
    for key,amount in events:
        if key not in seen:
            seen.add(key)
            total+=amount
    return total

def state(capture, refund):
    if capture <= 0 or refund < 0 or refund > capture:
        return "invalid"
    if refund == capture:
        return "refunded"
    if refund == 0:
        return "captured"
    return "partial"

def match(ref, expected, rows):
    key=ref.strip().replace('-','').upper()
    amounts=[amount for payment,amount in rows if payment.strip().replace('-','').upper()==key]
    if not amounts:
        return "missing"
    settled=sum(amounts)
    if settled==expected:
        return "matched"
    return "short" if settled<expected else "excess"
