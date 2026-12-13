"""Small case-centered regression for offline parameter selection; no solver."""
import numpy as np


def fit_effects(groups,dimensions,ridge=1e-6):
    xs=[];ys=[];slices=[];start=0
    for x,y in groups:
        x=np.asarray(x,float);y=np.asarray(y,float);assert x.shape==(len(y),dimensions)
        scale=1/np.sqrt(len(y));x=(x-x.mean(axis=0))*scale;y=(y-y.mean())*scale
        xs.append(x);ys.append(y);slices.append(slice(start,start+len(y)));start+=len(y)
    x=np.vstack(xs);y=np.concatenate(ys)
    inverse=np.linalg.inv(x.T@x+ridge*np.eye(dimensions));beta=inverse@x.T@y
    residual=y-x@beta
    meat=np.zeros((dimensions,dimensions))
    for section in slices:
        score=x[section].T@residual[section];meat+=np.outer(score,score)
    clusters=len(groups);df=max(1,len(y)-clusters-dimensions)
    correction=clusters/max(1,clusters-1)*(len(y)-1)/df
    covariance=inverse@meat@inverse*correction
    se=np.sqrt(np.maximum(0,np.diag(covariance)))
    return dict(coefficients=beta,standard_errors=se,t_values=beta/np.maximum(se,1e-12),
        clusters=clusters,rows=len(y),rank=int(np.linalg.matrix_rank(x)),ridge=ridge)
