# Whylight graph for LLM agents

This folder is the traceability graph of the repository around it, kept by Whylight
(`wl`). Use it to find out why code exists, what a change affects, and to record new requirements, designs and
their links. `wl` finds this folder from anywhere inside the repository.

## Orient yourself
```bash
wl outline                    # all nodes by layer, one line each, with their links
wl where src/orders.py        # nodes that reference a file + the requirements above them
wl context SD-3 --depth 2     # one node, its links, neighbourhood, schema and batch format
wl trace SD-3                 # what it serves (up to user requirements) and what serves it
wl show SR-5 --json
wl coverage                   # which requirements still lack design, code or tests
```
Before changing code, run `wl where` on the files you touch and keep the listed requirements true. After
changing code, run `wl lint`: a renamed or deleted symbol shows up as `symbol … not found`.

## Change the graph
Prefer one batch per logical change; it is applied all or nothing and recorded with your actor name:
```bash
wl apply --dry-run batch.yaml && wl apply batch.yaml
wl context SR-5 | tail -25     # prints the full batch format
```
Single changes: `wl add`, `wl update`, `wl link FROM TYPE TO`, `wl unlink`, `wl delete` (each takes
`--actor llm:<name>`). Editing `nodes/*.md` directly is fine too; run `wl sync --actor llm:<name>` afterwards
so the history names you instead of `files`.

## Rules
- Mark every node you create `author: llm` and `review: pending`. Never set `review: accepted`: that is the
  user's decision. Never change `author: user` nodes' meaning without being asked.
- User requirements are what people need, without technology. System requirements are testable. Design says
  how. A decision records the rejected alternatives. Code and test nodes point at real symbols through `sources`.
- Use the link types of `whylight.yaml` only between the layers it allows; `wl lint` must report 0 errors.
- Split a long requirement into children of the same layer (`parent: SR-25`) instead of one huge node; link
  the children, the parent is traced once all its children are.
- Reference instead of copying: `[[SR-5]]`, `[[code:repo:src/orders.py#OrderBook]]`,
  `[[pdf:specification.pdf#page=3|limits]]`.
- Quote YAML strings that contain `,` `:` `#` `[` or `{` inside flow mappings (`title: "a, b"`), or use block style.
- Do not edit `history.jsonl` by hand; it is the record of how the graph evolved.
