#!/usr/bin/env python3
"""Print the sources or family name listed in sources/config.yaml (used by the Makefile)."""
import argparse
import os
import yaml

parser = argparse.ArgumentParser()
parser.add_argument("--sources", action="store_true")
parser.add_argument("--family", action="store_true")
args = parser.parse_args()

config = yaml.safe_load(open(os.path.join("sources", "config.yaml")))
if args.sources:
    print(" ".join(os.path.join("sources", s) for s in config["sources"]))
if args.family:
    print(config["familyName"])
