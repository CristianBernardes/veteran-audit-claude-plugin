# Everything that must pass before a commit. It needs Rust and `rustup target add x86_64-unknown-linux-musl`.
MAKEFLAGS += --jobs=4 --output-sync=target

PROGRAM := target/x86_64-unknown-linux-musl/release/veteran-audit
CARGO_FOLDER := $(or $(CARGO_HOME),$(HOME)/.cargo)

.PHONY: check format lint test program
check: format lint test

format:
	+cargo fmt --check

lint:
	+cargo clippy --quiet --all-targets -- -D warnings

test: program
	+cargo test --quiet

# The program that goes with the plugin. It is static, so that it runs on any Linux, and has no path of this computer.
program: export CARGO_TARGET_X86_64_UNKNOWN_LINUX_MUSL_LINKER := rust-lld
program: export RUSTFLAGS := --remap-path-prefix=$(CARGO_FOLDER)=cargo --remap-path-prefix=$(CURDIR)=.
program:
	+cargo build --quiet --release --target x86_64-unknown-linux-musl
	install -D $(PROGRAM) skills/audit/bin/Linux-x86_64/veteran-audit
