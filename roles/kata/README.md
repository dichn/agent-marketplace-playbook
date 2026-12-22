# kata

Kata runtime: bare-metal MachineSet, Sandboxed Containers Operator, KataConfig

Inputs: see `meta/argument_specs.yml` (or `ansible-doc -t role -r roles kata`). Defaults: `defaults/main.yml`.

Opt-in only (`kata_enabled: true`, or `playbooks/kata.yml`). It launches a real `c5n.metal` node,
which is billed on AWS until you scale the MachineSet to 0 or delete it.
