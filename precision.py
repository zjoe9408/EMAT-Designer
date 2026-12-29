"""Dimensionless frequencies U=omega*h/cT, wavenumbers X=k*h, h=half thickness."""
from math import pi, tau, sqrt, factorial, comb
import numpy as np

def _cs(z):
    """cos(sqrt z), sinc(sqrt z) and derivative of sinc with respect to z."""
    x=np.sqrt(abs(z))
    c=np.where(z>=0,np.cos(x),np.cosh(x))
    s=np.where(z>=0,np.sin(x),np.sinh(x))/np.where(x==0,1,x)+(x==0)
    ds=np.where(abs(z)<1e-4,-1/6+z*(1/60-z/1680),(c-s)/(2*np.where(z==0,1,z)))
    return c,s,ds

def _low_a(a,b,r2):
    # Remove the zero-frequency factor of the antisymmetric determinant.
    # (sinc(q)cos(p)-sinc(p)cos(q))/(q²-p²) as a regular power series.
    p,q=b*r2-a,b-a
    cp,sp,dp=_cs(p)
    cq,sq,dq=_cs(q)
    h=hp=hq=0.
    for n in range(1,6):
        for j in range(n):
            i=n-1-j
            coef=(-1)**(n+1)*comb(2*n,2*j+1)/factorial(2*n+1)
            h+=coef*p**i*q**j
            if i:hp+=coef*i*p**(i-1)*q**j
            if j:hq+=coef*j*p**i*q**(j-1)
    t=4*(1-r2)
    v=b*sp*cq+t*a*q*h
    vp=b*dp*cq+t*a*q*hp
    vq=-b*sp*sq/2+t*a*(h+q*hq)
    return v,t*q*h-vp-vq,sp*cq+r2*vp+vq

def partials(X,U,r,s):
    """Return D, D_X and D_U, using derivatives in a=X² and b=U²."""
    a,b=np.asarray(X)**2,np.asarray(U)**2
    r2=r*r
    p,q=r2*b-a,b-a
    cp,sp,dp=_cs(p)
    cq,sq,dq=_cs(q)
    if s=='S':
        L,Lp,Lq=sq*cp,-sq*sp/2,dq*cp
        R,Rp,Rq=p*sp*cq,(sp+p*dp)*cq,-p*sp*sq/2
    else:
        L,Lp,Lq=sp*cq,dp*cq,-sp*sq/2
        R,Rp,Rq=q*sq*cp,-q*sq*sp/2,(sq+q*dq)*cp
    w=b-2*a
    v=w*w*L+4*a*R
    vp=w*w*Lp+4*a*Rp
    vq=w*w*Lq+4*a*Rq
    va=-4*w*L+4*R-vp-vq
    vb=2*w*L+r2*vp+vq
    if s=='A':
        small=(a<.01)&(b<.0004)
        if np.any(small):
            if np.ndim(small)==0:
                v,va,vb=_low_a(a,b,r2)
            else:
                v[small],va[small],vb[small]=_low_a(a[small],b[small],r2)
    return v,2*X*va,2*U*vb

def evaluate(name,x,u,r,correct=True):
    """Correct predicted frequencies at fixed X and compute dU/dX."""
    if name.startswith('SH'):
        y=np.hypot(x,int(name[2:])*pi/2)
        return y,np.divide(x,y,out=np.ones_like(y),where=y!=0)
    y=u
    if correct:
        for _ in range(9):
            v,dx,du=partials(x,y,r,name[0])
            if np.any(du==0):raise ValueError('遇到简并根，无法可靠校正频率')
            delta=v/du
            y=y-delta
            if np.all(abs(delta)<4e-13*(1+abs(y))):break
        else:raise ValueError(f'{name} 局部求根未收敛，请尝试缩小频段。')
        if np.any(y<=0):raise ValueError('局部求根偏离正频率分支')
    _,dx,du=partials(x,y,r,name[0])
    if np.any(du==0):raise ValueError('简并点处群速度无法确定')
    return y,-dx/du

def predict(x,l,b,v,r,e,w):
    # Cubic Hermite predictor, corrected on the original equation.
    t=(x-l)/(r-l)
    return b+(e-b)*t*t*(3-2*t)+(r-l)*t*(1-t)*((1-t)*v-t*w)

def adapt(name,x,y,r,scale,ct,top):
    # Estimate errors at actual branch midpoints. Only split failing intervals.
    x=x.copy();y=y.copy()
    if name.startswith('SH'):
        y,v=evaluate(name,x,y,r)
    else:
        y[1:],slope=evaluate(name,x[1:],y[1:],r)
        v=np.r_[2*sqrt(1-r*r) if name=='S0' else 0.,slope]
    pending=np.arange(len(x)-1)
    for level in range(18):
        i=pending
        l,b,g=x[i],y[i],v[i]
        h,e,w=x[i+1],y[i+1],v[i+1]
        m=(l+h)*.5
        guess=predict(m,l,b,g,h,e,w)
        u,d=evaluate(name,m,guess,r)
        if np.any(abs(u-guess)>.5*(h-l)/r):
            raise ValueError('邻近分支无法可靠区分，请缩小频段')
        split=(abs(u-(b+e)/2)*scale>1e-6)|(abs(d-(g+w)/2)*ct>.1)
        split&=np.minimum(np.minimum(b,e),u)<=top
        if not np.any(split):break
        j=i[split]+1
        x,y,v=(np.insert(a,j,z[split]) for a,z in ((x,m),(y,u),(v,d)))
        centers=j+np.arange(len(j))
        pending=np.sort(np.r_[centers-1,centers])
    else:raise ValueError('局部曲率过大，自适应加密未达到容差')
    # Insert extrema as real nodes to preserve both roots arbitrarily close to ZGV.
    for i in np.flatnonzero(v[:-1]*v[1:]<0)[::-1]:
        l,h=x[i],x[i+1]
        for _ in range(38):
            m=(l+h)/2
            guess=predict(m,x[i],y[i],v[i],x[i+1],y[i+1],v[i+1])
            u,d=evaluate(name,m,guess,r)
            if d*v[i]>0:l=m
            else:h=m
        x,y,v=(np.insert(a,i+1,t) for a,t in ((x,m),(y,u),(v,0.)))
    return x,y,v

class Branch(tuple):
    """Keep the model on each branch, including after GUI mode filtering."""
    def __new__(cls,values,name,r,h,ct):
        obj=super().__new__(cls,values)
        obj.model=(name,r,h,ct)
        return obj

    def point(self,k,i):
        name,r,h,ct=self.model
        scale=ct/1000/(tau*h)
        X,F,C=self
        if k==X[i]:return F[i],C[i]
        if k==X[i+1]:return F[i+1],C[i+1]
        x=k*h
        pred=predict(x,X[i]*h,F[i]/scale,C[i]/ct,X[i+1]*h,F[i+1]/scale,C[i+1]/ct)
        u,d=evaluate(name,x,pred,r)
        return u*scale,d*ct

    def inverse(self,i,target=None,cap=None):
        """Safeguarded Newton iteration on this branch for f=f0 or cp=cap."""
        k,f,c=self
        a,b=k[i],k[i+1]
        offset=0 if target is None else target
        slope=0 if cap is None else cap/(tau*1000)
        left,right=f[i]-offset-slope*a,f[i+1]-offset-slope*b
        if left==0:return a,f[i],c[i]
        if right==0:return b,f[i+1],c[i+1]
        if left*right>0:raise ValueError('目标不在当前分支区间内')
        x=a+(b-a)*(-left)/(right-left)
        for _ in range(52):
            y,v=self.point(x,i)
            err=y-offset-slope*x
            grad=v/(tau*1000)-slope
            if err==0 or b-a<2e-13*max(1,x):return x,y,v
            if err*left>0:a=x
            else:b=x
            step=err/grad if grad else np.inf
            if abs(step)<2e-13*max(1,x):return x,y,v
            x=x-step if a<x-step<b else (a+b)/2
        raise ValueError('指定频率的波数求根未收敛')

    def boundary(self,F):
        # Preserve an exact sample at the upper limit for plot and export.
        k,f,c=self
        cut=np.flatnonzero((f[:-1]-F)*(f[1:]-F)<0)
        if not len(cut):return self
        pts=[self.inverse(i,target=F) for i in cut]
        result=tuple(np.insert(a,cut+1,v) for a,v in zip(self,([p[0] for p in pts],F,[p[2] for p in pts])))
        return Branch(result,*self.model)

    def crossings(self,value,axis,F):
        k,f,c=self
        if value<0:return
        x,y=(k,f) if axis==0 else (f,k)
        z=x-value
        # A frequency rounded by a few ulps at a stationary point represents one root.
        if axis:
            z[(c==0)&(abs(z)<=8*np.spacing(max(value,1e-12)))]=0
        exact=np.flatnonzero(z==0)
        pts=[(y[i],c[i]) for i in exact]
        for i in np.flatnonzero(z[:-1]*z[1:]<0):
            if axis:
                root,_,vel=self.inverse(i,target=value)
                pts.append((root,vel))
            else:pts.append(self.point(value,i))
        for out,cg in sorted(pts):
            if (axis and value<=F) or (not axis and out<=F+1e-13):yield out,cg

