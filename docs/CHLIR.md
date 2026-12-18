# CHLIR 1 · reversible local interchange

Use a trusted `chl-engine` built from this checkout. `lift` converts all records in a supported binary into ASCII. `assemble` consumes the listing alone and validates the resulting binary with the normal reader. Neither command executes scripts, follows source paths or calls a game library. Keep private listings with their inputs. Public tests use only original examples.

## Try it on an original program

From the repository root, with the path to the freshly built executable in ENGINE, use a fresh directory outside Git.

~~~sh
set -eu
umask 077
work=$(mktemp -d)
python3 -B -c 'from tools.wait_probe import program; import sys; sys.stdout.buffer.write(program("ci","pending",signals=True)[0])' > "$work/own.chl"
timeout 10s "$ENGINE" lift ci < "$work/own.chl" > "$work/own.chlir"
timeout 10s "$ENGINE" assemble ci < "$work/own.chlir" > "$work/rebuilt.chl"
cmp "$work/own.chl" "$work/rebuilt.chl"
~~~

The other profile is `bw120`. Use binary streams with Windows tools. For example, Python's `subprocess.run` accepts bytes as input and returns bytes in captured stdout. Never redirect output back to the input file. The shell truncates it before starting the process.

## Records

Use one ASCII space between fields and terminate every line with LF or CRLF. Each integer is an unsigned 32-bit decimal. The sample below is a single original CHL 7 program.

~~~text
chlir 1 7
globals 0
scripts 1
script S5 L0 1 0 0 0 @Idle @example.txt
code 1
L0 end 0 0 0 1
autorun 1
entry S5
data 0
done
~~~

- The header declares the format and CHL version. The CLI profile must agree.
- `globals` counts consecutive `global @name` rows. `scripts` counts declarations. Each script declares its ID, first instruction, kind, visible global count, parameter count, local count, name and source. Follow it with that many `local @name` rows.
- `code` counts instructions. Each contains the sequential label, mnemonic, operand, mode, encoded type and original line number. Branches and handlers refer to labels prefixed with L. S denotes a script ID and N a native function number in this profile. Other operands are raw unsigned words, including binary32 bit patterns. The mnemonic table is in [interchange.hpp](../engine/interchange.hpp). The assembler checks synchronous call and asynchronous start against the encoded mode.
- `autorun` counts ordered `entry S...` rows. Zero entries are valid. `data` counts bytes in consecutive `part @...` rows of 64 decoded bytes each, with a possibly shorter final row.
- CHL 8 adds `tasks` followed by the larger of 512 and the declared count of `slot A B` records. These preserve both words including padding. Next, `initializers` counts `init bits @name` records. Only the reader's supported type 2 is accepted. Finish with `done` and no further data.
- The prefix @ starts a byte string. Printable ASCII except space and percent is literal. Everything else uses percent followed by two hexadecimal digits. Names cannot contain NUL. Empty names use @ alone. There is no locale conversion.

An edited operation can change execution. Adding instructions also requires updating the instruction count, all affected labels, script starts and control-flow references. The assembler refuses mismatched labels, unknown targets and invalid profile fields. A successful round trip proves structural preservation. It cannot establish the meaning of arbitrary operands or recover source comments, variable types absent from the file or the original C++ program.

## Bounds

The input reader enforces 16 MiB, 500,000 instructions, 65,536 scripts and 250,000 locals in aggregate. The text limit of 128 MiB allows expansion of escaped bytes and decimal fields. The 7,168 byte record buffer holds two fully escaped 1,024 byte names plus declaration fields. The separate binary budget is enforced before appending each field. Error messages refer to the current source record during parsing and to the underlying binary checks during link validation.
