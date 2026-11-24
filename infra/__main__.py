"""Pulumi entry point. Run `pulumi preview` from infra/ once a stack and a provider exist; never `up` without review."""

import pulumi

from open_english_infra.stack import StackConfig, build

build(StackConfig.from_pulumi(pulumi.Config("open-english")))
