# NOVA bootstrap lexer (prototype)

This directory contains the first executable piece of the NOVA bootstrap toolchain.

## Current scope

The lexer recognizes only syntax already described in `docs/LANGUAGE-SPEC.md`:

- identifiers and the keywords listed in the current draft;
- string values written as `<@text>`;
- integer values written as `<$123>`;
- custom values written as `<value>`;
- the standalone `$` numeric type marker used in function signatures;
- braces, parentheses, commas, colons and basic arithmetic/equality operators;
- newline separators;
- the documented `# comment #` and `#! multiline comment !#` forms.

It reports malformed values, unterminated comments and unsupported characters with line/column information.

## Run

From the repository root:

```sh
python -m unittest discover -s tests -v
```

## Important limitations

This is deliberately not a parser or compiler. It does not build an AST, check types,
execute programs, emit bytecode or generate native machine code. It also does not
settle syntax that remains open in the language specification.

The language specification is authoritative. When a syntax rule changes, update the
specification and its tests before extending the lexer.
