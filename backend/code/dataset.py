"""Independent public practice images; no formal-data generator."""
import os
import numpy as np
DEFAULT_N=48
DEFAULT_SIZE=512
def load_npz(path):
    with np.load(path,allow_pickle=False) as data:
        return {'images':data['images'],'sample_ids':data['sample_ids']}
def save_npz(path,images,sample_ids):
    os.makedirs(os.path.dirname(path) or '.',exist_ok=True)
    np.savez_compressed(path,images=np.asarray(images,dtype=np.uint8),sample_ids=np.asarray(sample_ids))
def load_benchmark(cache_dir='data',n=48,**kwargs):
    data=load_npz(os.path.join(cache_dir,'training.npz'))
    return {key:value[:n] for key,value in data.items()}
def to_samples(dataset):
    return [{'sample_id':str(sid),'image':image} for sid,image in zip(dataset['sample_ids'],dataset['images'])]
