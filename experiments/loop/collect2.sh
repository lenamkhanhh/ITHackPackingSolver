# collect2.sh TAG... : wait for every run of the tags, download in parallel, merge the rows (run in the scratchpad)
one() { O=res_$1; mkdir -p $O; while read id u s; do ( until [ "$(gh run view $id -R $u/bolt-bench --json status --jq .status 2>/dev/null)" = completed ]; do sleep 20; done
 n=$(gh api "repos/$u/bolt-bench/actions/runs/$id/artifacts?per_page=100" --jq '.artifacts[].name'); for a in $n; do [ -d $O/$u/$a ] || echo $a; done | xargs -P 6 -I{} gh run download $id -R $u/bolt-bench -n {} -D $O/$u/{} ) & done < runs_$1.txt; wait
 cat $O/*/*/*.jsonl > $O/all.jsonl; echo "$1 $(wc -l < $O/all.jsonl) rows"; }
for t in "$@"; do one $t & done; wait
