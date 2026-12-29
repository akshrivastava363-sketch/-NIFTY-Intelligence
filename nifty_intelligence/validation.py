import numpy as np
from sklearn.metrics import accuracy_score,balanced_accuracy_score,f1_score,log_loss

def brier(y,probs,classes):
    truth=np.column_stack([(np.asarray(y)==c).astype(float) for c in classes])
    return float(np.mean(np.sum((probs-truth)**2,axis=1)))

def metrics(y,probs,classes):
    pred=np.asarray(classes)[probs.argmax(axis=1)]
    return {"accuracy":float(accuracy_score(y,pred)),
      "balanced_accuracy":float(balanced_accuracy_score(y,pred)),
      "macro_f1":float(f1_score(y,pred,average="macro",zero_division=0)),
      "brier":brier(y,probs,classes),
      "log_loss":float(log_loss(y,probs,labels=list(classes))),"samples":int(len(y))}

def abstention(y,probs,classes,min_coverage,floor):
    confidence=probs.max(axis=1); pred=np.asarray(classes)[probs.argmax(axis=1)]
    candidates=sorted(set([float(floor)]+list(np.quantile(confidence,np.linspace(.1,.95,30)))))
    best=None
    for threshold in candidates:
        mask=confidence>=threshold; coverage=float(mask.mean())
        if coverage<min_coverage or not mask.any(): continue
        accuracy=float(np.mean(pred[mask]==np.asarray(y)[mask]))
        score=(accuracy,coverage,-threshold)
        if best is None or score>best[0]:
            best=(score,{"threshold":float(threshold),"coverage":coverage,"selective_accuracy":accuracy})
    return best[1] if best else {"threshold":max(float(floor),.60),"coverage":0.0,"selective_accuracy":None}
