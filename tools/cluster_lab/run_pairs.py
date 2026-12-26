import psutil; psutil.Process().cpu_affinity([8,9,10,11]); psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
import lat, sys
lat.pair_table(case=sys.argv[1], K=int(sys.argv[2]), out=sys.argv[3], ids=tuple(sys.argv[4].split(',')))

