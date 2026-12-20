"""Local, explicit raw-footage labels. No project edits or reference videos are mined."""
import hashlib
import json
import random
from pathlib import Path

import numpy as np

CLASSES=["retain","review","remove"]
FEATURES=["duration","voice_fraction","silence_seconds","pause_seconds","voice_boundaries",
          "scene_boundaries","shot_seconds","blur_fraction","shake_fraction","repeat_fraction"]
SCHEMA=1


def segments(report,duration):
    events=report["events"]
    edges={0.,duration}
    for event in events:
        if event["kind"] in ("Silence","Voice activity","Possible repeated take","Possible shake",
                             "Possible blur","Scene boundary","Long pause"):
            edges.update([event["start"],event["end"]])
    starts=[0.]
    for t in sorted(edges):
        if t-starts[-1]>=.4 and duration-t>=.4:
            starts.append(t)
    starts.append(duration)
    for left,right in zip(starts,starts[1:]):
        for a in np.arange(left,right,5.):
            b=min(float(a)+5,right)
            if b-a<.001:
                continue
            def span(kind):
                return min(b-a,sum(max(0,min(e["end"],b)-max(e["start"],a))
                                   for e in events if e["kind"]==kind))
            def fraction(kind):
                return span(kind)/(b-a)
            def boundaries(kind):
                return sum(a<=t<b for e in events if e["kind"]==kind for t in {e["start"],e["end"]})
            shot=next((e for e in events if e["kind"]=="Scene" and e["start"]<=a<e["end"]),None)
            values=[b-a,fraction("Voice activity"),span("Silence"),span("Long pause"),
                    boundaries("Voice activity"),boundaries("Scene boundary"),
                    shot["end"]-shot["start"] if shot else duration,
                    fraction("Possible blur"),fraction("Possible shake"),fraction("Possible repeated take")]
            yield dict(start=round(float(a),6),end=round(b,6),
                       features=dict(zip(FEATURES,[round(float(v),6) for v in values])))


def baseline(x):
    if max(x["blur_fraction"],x["shake_fraction"],x["repeat_fraction"])>.25:
        return "review"
    if x["silence_seconds"]>=1.2 and not x["voice_fraction"]:
        return "remove"
    return "retain" if x["voice_fraction"]>.5 else "review"


def predict(model,x):
    v=(np.array([x[f] for f in FEATURES])-model["mean"])/model["scale"]
    return model["classes"][int(np.argmax(np.array(model["weights"])@v+model["bias"]))]


def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj,sort_keys=True,indent=2),encoding="utf8")
    temp.replace(path)


def prepare(rows,seed=42):
    # A content hash is one group even across projects. A shared recording tag
    # also groups re-encodes and excerpts of the same session.
    groups={}
    for r in rows:
        groups.setdefault(r["sha"],set()).add(r["recording"].strip().casefold())
    if any(len(tags)>1 for tags in groups.values()):
        raise ValueError("Conflicting recording tags for identical files. Reconcile labels first.")
    data={}
    for r in rows:
        key=r["sha"],r["start"],r["end"]
        if key in data and data[key]["label"]!=r["label"]:
            raise ValueError("Conflicting human labels for the same source range.")
        data[key]=r
    names=sorted({r["recording"].strip().casefold() for r in rows})
    if len(names)<9 or len(data)<45:
        raise ValueError(f"Need 9 independent recordings and 45 labels. Found {len(names)} recordings and {len(data)} labels.")
    rng=random.Random(seed)
    n=max(2,len(names)//5)
    for _ in range(500):
        rng.shuffle(names)
        splits={}
        for name,tags in zip(("test","validation","train"),(names[:n],names[n:2*n],names[2*n:])):
            splits[name]=[r for r in data.values() if r["recording"].strip().casefold() in tags]
        if all(sum(r["label"]==c for r in split)>=minimum
               for split,minimum in [(splits["train"],5),(splits["validation"],1),(splits["test"],1)]
               for c in CLASSES):
            return splits
    raise ValueError("Insufficient class coverage across independent recordings.")


def metrics(rows,model=None):
    actual=[r["label"] for r in rows]
    guesses=[predict(model,r["features"]) if model else baseline(r["features"]) for r in rows]
    result={}
    for label in CLASSES:
        tp=sum(a==g==label for a,g in zip(actual,guesses))
        count=guesses.count(label)
        result[label]=dict(precision=tp/count if count else None,recall=tp/actual.count(label),
                           false_positives=count-tp,support=actual.count(label))
    return result


def fit(splits):
    train=splits["train"]
    x=np.array([[r["features"][f] for f in FEATURES] for r in train],dtype=float)
    mean=x.mean(axis=0)
    scale=x.std(axis=0)
    scale[scale<1e-10]=1
    x=(x-mean)/scale
    y=np.eye(len(CLASSES))[[CLASSES.index(r["label"]) for r in train]]
    # Full-batch softmax regression with equal aggregate weight per class.
    sample_weight=(y/y.sum(axis=0)).sum(axis=1,keepdims=True)/len(CLASSES)
    candidates=[]
    for penalty in (.001,.01,.1):
        weights=np.zeros((len(FEATURES),len(CLASSES)))
        bias=np.zeros(len(CLASSES))
        step=1/(1+(sample_weight*x*x).sum()+penalty)
        for _ in range(800):
            logits=x@weights+bias
            probs=np.exp(logits-logits.max(axis=1,keepdims=True))
            probs/=probs.sum(axis=1,keepdims=True)
            residual=(probs-y)*sample_weight
            weights-=step*(x.T@residual+penalty*weights)
            bias-=step*residual.sum(axis=0)
        model=dict(classes=CLASSES,weights=weights.T.tolist(),bias=bias.tolist(),
                   mean=mean.tolist(),scale=scale.tolist(),l2=penalty,
                   schema=SCHEMA,features=FEATURES,numpy=np.__version__,algorithm="softmax-v1")
        score=metrics(splits["validation"],model)
        model["validation_macro_recall"]=sum(s["recall"] for s in score.values())/3
        candidates.append(model)
    return max(candidates,key=lambda m:m["validation_macro_recall"])


def experiment(store,action):
    root=store.path.parent/"lab"
    rows=store.query("SELECT * FROM labels WHERE schema=? ORDER BY sha,start,end,asset",(SCHEMA,))
    for r in rows:
        r["features"]=json.loads(r["features"])
    splits=prepare(rows)
    version=hashlib.sha256(json.dumps(splits,sort_keys=True).encode()).hexdigest()[:16]
    folder=root/version
    for name,subset in splits.items():
        save(folder/(name+".json"),subset)
    if action=="prepare":
        return version
    if action=="train":
        save(folder/"model.json",dict(fit(splits),version=version))
        return version
    model=json.loads((folder/"model.json").read_text())
    result=dict(version=version,baseline=metrics(splits["test"]),classifier=metrics(splits["test"],model))
    save(folder/"evaluation.json",result)
    if action=="activate":
        save(root/"active.json",model)
    return result


if __name__=="__main__":
    import argparse
    from .main import projects
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["prepare","train","evaluate","activate"])
    try:
        print(json.dumps(experiment(projects,parser.parse_args().action),indent=2))
    except (ValueError,FileNotFoundError) as exc:
        raise SystemExit(str(exc))

