from workflows import net, state, match
from inputs import parse,whole
TITLE='LedgerMatch'
PROMPT='Close the campus shop ledger. Find the payout that still needs a follow-up.'
FIELDS=[
 ('events','Payment notifications','Payment reference, event ID, signed amount (paise)','A,A-01,1000\nA,A-01,1000\nB,B-01,1000'),
 ('settled','Settlement lines','Line ID, payment reference, settled amount (paise)','S-01,A,500\nS-02,A,500\nS-03,B,900'),
 ('refunds','Refund review','Payment reference, amount captured, cumulative refund (paise)','A,1000,0\nB,1000,200')]
def normalized(value):
    return value.strip().replace('-','').upper()
def evaluate(data):
    events=parse(data['events'],[str,str,int],'Payment notifications')
    lines=parse(data['settled'],[str,str,int],'Settlement lines')
    refunds=parse(data['refunds'],[str,whole,int],'Refund review')
    unique_events=[]
    seen_event_ids=set()
    seen_payments=set()
    for ref,event_id,amount in events:
        if event_id in seen_event_ids:
            continue
        seen_event_ids.add(event_id)
        if amount > 0:
            payment=normalized(ref)
            if payment in seen_payments:
                continue
            seen_payments.add(payment)
        unique_events.append((ref,event_id,amount))
    events=unique_events
    if len({i for i,_,_ in lines})!=len(lines):
        raise ValueError('Settlement line IDs must be unique')
    if any(cap==0 for _,cap,_ in refunds):
        raise ValueError('Refund review: capture must be positive')
    rows=[(ref,amount) for _,ref,amount in lines]
    balances=[]
    for ref in dict.fromkeys(normalized(r) for r,_,_ in events):
        expected=net([(k,a) for r,k,a in events if normalized(r)==ref])
        settled=sum(a for r,a in rows if normalized(r)==ref)
        balances.append((ref,expected,settled,expected-settled,match(ref,expected,rows)))
    headers=['Payment','Expected (paise)','Settled (paise)','Difference (paise)','Result']
    return [('Follow-up exceptions',headers,balances),
            ('All payments',headers,balances),('Refund review',['Payment','Refund state'],[(r,state(c,v)) for r,c,v in refunds])]
