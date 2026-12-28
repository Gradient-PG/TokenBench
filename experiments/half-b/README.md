# Half B agent task

Use Python 3.11 or later with pytest installed. Give each scaffold the exact
contents of `task.txt` and a fresh working directory containing the two files
from `fixture/`.

## Start a run

Run these commands from the TokenBench repository root:

```sh
repo="$PWD"
fixture="$repo/experiments/half-b/fixture"
run_dir=$(mktemp -d)
cp "$fixture/discount.py" "$fixture/test_discount.py" "$run_dir/"
printf 'Agent working directory: %s\n' "$run_dir"
```

Use the printed path as the agent's working directory. Before the fix, two tests
pass and `test_discount_larger_than_price` fails. To reset the task or run another
scaffold, run the block again to create a fresh copy.

## Check the result

From the same terminal session, run:

```sh
cmp "$fixture/test_discount.py" "$run_dir/test_discount.py" &&
  (cd "$run_dir" && "$repo/.venv/bin/python" -B -m pytest -q -p no:cacheprovider)
```

The run succeeds if `test_discount.py` is byte-for-byte identical to the
original, all three tests pass, and the only change to the task files is in
`discount.py`.
