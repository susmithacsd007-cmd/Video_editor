import av
import cv2 as cv
import numpy as np
from scenedetect.detectors import ContentDetector


def motion(a,b):
    points = cv.goodFeaturesToTrack(a, 100, .02, 8)
    if points is None or len(points)<15:
        return None
    moved, status, _ = cv.calcOpticalFlowPyrLK(a,b,points,None)
    good = status.ravel()==1
    if good.sum()<12:
        return None
    matrix, mask = cv.estimateAffinePartial2D(points[good],moved[good])
    if matrix is None or mask.mean()<.7:
        return None
    return matrix[:,2]


def save(path,image):
    ok, data = cv.imencode(".jpg",image)
    if not ok:
        raise ValueError("Thumbnail encoding failed")
    path.write_bytes(data.tobytes())


def analyze(path, out, duration, emit, progress):
    detector = ContentDetector(threshold=22, min_scene_len=3)
    times, cuts, samples = [], [0.], []
    last = None
    next_time = 0
    last_pct = -1
    with av.open(str(path)) as stream:
        for frame in stream.decode(video=0):
            t = frame.time
            if t is None:
                continue
            t = max(0., t)
            times.append(t)
            image = frame.reformat(width=320,height=max(2,int(320*frame.height/frame.width)),
                                   format="bgr24").to_ndarray()
            for idx in detector.process_frame(len(times)-1,image):
                if times[idx]-cuts[-1] >= .2 and times[idx]<duration:
                    cuts.append(times[idx])
            pct = min(50,2+int(48*t/duration))
            if pct!=last_pct:
                progress(pct, "Decoding frames and detecting boundaries")
                last_pct=pct
            if t<next_time:
                continue
            next_time=t+.119
            gray=cv.cvtColor(image,cv.COLOR_BGR2GRAY)
            hist=cv.calcHist([image],[0,1,2],None,[8,8,8],[0,256]*3)
            hist=cv.normalize(hist,None,norm_type=cv.NORM_L1)
            delta=motion(last,gray) if last is not None else None
            last=gray
            samples.append((t,hist,cv.Laplacian(gray,cv.CV_32F).var(),gray.std(),delta))
    if not samples:
        raise ValueError("No timestamped frames")
    progress(52,"Comparing shots and motion")
    cuts.append(duration)
    for i,t in enumerate(cuts[1:-1],1):
        emit("Scene boundary",t,t,"PySceneDetect content threshold crossed")
        before=[s[1] for s in samples if max(cuts[i-1],t-.6)<=s[0]<t]
        after=[s[1] for s in samples if t<=s[0]<min(cuts[i+1],t+.6)]
        if min(len(before),len(after))<2:
            continue
        def distance(a,b):
            return cv.compareHist(a,b,cv.HISTCMP_BHATTACHARYYA)
        if distance(before[0],before[-1])<.35 and distance(after[0],after[-1])<.35:
            diff=distance(np.mean(before,axis=0),np.mean(after,axis=0))
            if diff>.3:
                emit("Possible shot change",t,t,"Persistent change in colour distribution",True)
            if .3<diff<.65:
                emit("Possible angle change",t,t,"Partial palette overlap across a cut. Viewpoint unverified.",True)

    blur_start = None
    shifts=[]
    last_shake=-1
    for t,_,sharp,contrast,delta in samples+[(duration,None,100,0,None)]:
        if sharp<35 and contrast>20:
            if blur_start is None:
                blur_start=t
        elif blur_start is not None:
            if t-blur_start>=.75:
                emit("Possible blur",blur_start,t,"Sustained low edge detail",True)
            blur_start=None
        if delta is None or any(t-.25<c<=t for c in cuts):
            shifts=[]
            continue
        shifts=(shifts+[delta])[-5:]
        if len(shifts)==5 and t-last_shake>1 and sum(np.dot(a,b)<-9 for a,b in zip(shifts,shifts[1:]))>=3:
            emit("Possible shake",max(0,t-.65),t,"Repeated global motion reversals",True)
            last_shake=t

    progress(55,"Building contact sheet")
    targets=[(a+b)/2 for a,b in zip(cuts,cuts[1:])]
    sheet=[]
    selected=set(np.linspace(0,len(targets)-1,min(len(targets),12),dtype=int))
    with av.open(str(path)) as stream:
        frames=stream.decode(video=0)
        frame=next(frames)
        for i,target in enumerate(targets):
            while frame.time is None or frame.time<target:
                following=next(frames,None)
                if following is None:
                    break
                frame=following
            thumb=np.zeros((144,256,3),np.uint8)
            scale=min(256/frame.width,144/frame.height)
            w,h=max(1,int(frame.width*scale)),max(1,int(frame.height*scale))
            x,y=(256-w)//2,(144-h)//2
            thumb[y:y+h,x:x+w]=frame.reformat(width=w,height=h,format="bgr24").to_ndarray()
            save(out/f"{i}.jpg",thumb)
            emit("Scene",cuts[i],cuts[i+1],f"Scene {i+1}",False,i)
            if i in selected:
                cv.putText(thumb,f"{cuts[i]:.2f}s",(7,132),cv.FONT_HERSHEY_SIMPLEX,.48,(255,255,255),1,cv.LINE_AA)
                sheet.append(thumb)
    cols=min(3,len(sheet))
    while len(sheet)%cols:
        sheet.append(np.zeros_like(sheet[0]))
    save(out/"sheet.jpg",np.vstack([np.hstack(sheet[i:i+cols]) for i in range(0,len(sheet),cols)]))
    return len(times),len(samples)

