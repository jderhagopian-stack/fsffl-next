"""Corrected XIV/XVIII inference; only accepted 2026 evaluation coordinates."""
from math import exp, fsum, log, log1p, tanh, isfinite

POSITIONS = ('QB', 'RB', 'WR', 'TE')
THRESHOLD = dict(zip(POSITIONS, (20, 10, 5, 3)))

def linear(x, c):
    return fsum(a*b for a,b in zip(x,c,strict=True))

def logistic(x):
    q=exp(-abs(x))
    return 1/(1+q) if x>=0 else q/(1+q)

def logit(p):
    return log(p)-log1p(-p)

def clip(x,l,h):
    return min(max(x,l),h)

def infer(anchor, weekly, fit, bridge, correction, cut, nodes=None):
    pos=anchor['position']; rook=anchor['rookie']; th=THRESHOLD[pos]
    points,usage,weeks=weekly
    if (cut not in range(1,19) or type(weeks) is not int or not 1<=weeks<=cut
            or not isfinite(points) or not isfinite(usage) or usage<0):
        raise ValueError('Missing or inconsistent completed-week evidence')
    bits=[float(pos==p) for p in POSITIONS]
    age0=anchor['age']
    age=clip(((25 if age0 is None else age0)-25)/3,-2,5)
    agef=[age,age**2,float(age0 is None)]
    curpg=max(points,0)/weeks; curu=usage/weeks
    if rook:
        pick=anchor['pick']
        f=agef+[log1p(260 if pick is None else clip(pick,1,300))/5,
            float(pick is None),log1p(curpg),log1p(curu/th),weeks/12,1.]
    else:
        prior=anchor['core']/anchor['games']; u=anchor['usage']; g0=anchor['games']/18
        bp=max((points+4*prior)/(weeks+4),0); bu=(usage+4*u)/(weeks+4)
        deltas=[clip(v,-3,3) for v in (log1p(bp)-log1p(max(prior,0)),
                    log1p(bu)-log1p(max(u,0)),(weeks+4*g0)/(cut+4)-g0)]
        bx=[1.]+bits[1:]+deltas+[b*d for b in bits[1:] for d in deltas]
        p=logistic(logit(anchor['p'])+2*tanh(linear(bx,bridge['prob_coef'])/2))
        f=agef+[log1p(max(prior,0)),log1p(u/th),anchor['games']/17,
                log1p(bp),log1p(bu/th),weeks/12,log1p(curpg),log1p(curu/th),
                anchor['p'],log1p(anchor['mu']/17),1.]
    vec=bits+f+[b*y for b in bits[1:] for y in f]
    x=[(v-m)/s for v,m,s in zip(vec,fit['scaler_mean'],fit['scaler_scale'],strict=True)]
    if rook:
        p=logistic(linear(x,fit['active_coef'][0])+fit['active_intercept'][0])
    logits=[linear(x,c)+b for c,b in zip(fit['role_coef'],fit['role_intercept'],strict=True)]
    ex=[exp(q-max(logits)) for q in logits]; shares=[z/fsum(ex) for z in ex]
    means=[clip(linear(x,m['coef'])+m['intercept'],.1,650) for m in fit['means']]
    # The governed XVIII current rookie path remains XIV, just as in the reference.
    if not rook and pos!='QB':
        u=log1p(curu/th); ef=log1p(max(points,0)/max(usage,1))
        cf=[u,ef,u*ef,log1p(anchor['usage']/th),weeks/12,0.,age,
            log1p(anchor['careerprod']),*bits[1:]]
        cx=[1.]+[(v-m)/s for v,m,s in zip(cf,correction['mean'],correction['scale'],strict=True)]
        p=logistic(logit(p)+2*tanh(linear(cx,correction['coef'])/2))
    probs=[p*q for q in shares]
    quantiles=None
    if nodes:
        values=sorted([(m*v,q/len(n)) for m,q,n in zip(means,probs,nodes,strict=True) for v in n])
        quantiles=[]; acc=1-p; i=0
        for quantile in (.1,.25,.5,.75,.9):
            val=values[i-1][0] if i else 0.
            while acc<quantile and i<len(values):
                val,w=values[i]; acc+=w; i+=1
            quantiles.append(val)
    return fsum(a*b for a,b in zip(probs,means)),p,probs,means,quantiles

def infer_from_package(anchor, weekly, fit_package, ratio_package, *, year_index, cut):
    """Use the separately verified per-player anchor with the fixed 2026 fit."""
    if type(year_index) is not int or year_index not in (2, 3):
        raise ValueError("only Years 2 and 3 are qualified")
    if fit_package.get("season") != 2026:
        raise ValueError("only the qualified 2026 package is supported")
    family = "rookie" if anchor["rookie"] else "prior_history"
    f = fit_package["fits"][f"{family}|{year_index}|2026"]
    pos = anchor["position"]
    nodes = [ratio_package[str(float(shapes[pos]))] for shapes in f["shapes"]]
    return infer(
        anchor, weekly, f, fit_package["bridge"][str(year_index)],
        fit_package["correction"][str(year_index)], cut, nodes,
    )
