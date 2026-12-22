#!/usr/bin/env python3
"""Finds things our plugins and theme components use that a Discourse checkout no longer has.

  core_scan.py --core PATH [--baseline PATH] NAME=PATH [NAME=PATH ...]

Checks imports of core modules and their named exports, api.modifyClass targets that are now
Glimmer components, site settings, and Ruby gems. With --baseline (the version running now),
only problems that are new in --core fail; the rest are listed as already there.
Exit code: 0 = nothing new is missing, 1 = something is.
"""
import argparse
import re
import sys
from pathlib import Path

JS = (".js", ".gjs", ".ts", ".gts")
IMPORT = re.compile(r"^\s*import\s+(?!type\b)([^;'\"]*?)\s*from\s*[\"']([^\"']+)[\"'](?!\s*with\s*\{[^}]*optional)", re.M | re.S)
SKIP_DIRS = {"node_modules", ".git", "vendor", "public", "test", "spec", "tests"}


def read(path):
    return path.read_text(encoding="utf-8", errors="replace")


def files(root, suffixes):
    for p in sorted(root.rglob("*")):
        if p.suffix in suffixes and p.is_file() and not SKIP_DIRS & set(p.relative_to(root).parts[:-1]):
            yield p


class Core:
    def __init__(self, root):
        self.front = root / "frontend/discourse"
        if not self.front.is_dir():
            sys.exit(f"{root} is not a Discourse checkout")
        self.shims = set()
        for f in self.front.glob("app/**/*shim*.js"):
            self.shims |= set(re.findall(r"loaderShim\(\s*[\"']([^\"']+)", read(f)))
        self.settings = set()
        for f in [root / "config/site_settings.yml", *root.glob("plugins/*/config/settings.yml")]:
            self.settings |= set(re.findall(r"^  ([a-z][a-z0-9_]+):", read(f), re.M))
        self.setting_methods = read(root / "app/models/site_setting.rb") + read(root / "lib/site_setting_extension.rb")
        self.gems = set(re.findall(r"^    ([\w.-]+) \(", read(root / "Gemfile.lock"), re.M))

    def module(self, name):
        """Path of a core module, True when core provides it another way, None when it is gone."""
        if name in self.shims:
            return True
        name = re.sub(r"^(select-kit|float-kit|truth-helpers|admin)/", r"discourse/\1/", name)
        if not name.startswith("discourse/"):
            return True
        rest = name.removeprefix("discourse/")
        for base in (self.front / "app" / rest, self.front / rest):
            for s in JS:
                for p in (base.with_name(base.name + s), base / f"index{s}"):
                    if p.is_file():
                        return p
        return None

    def exports(self, path):
        src = read(path)
        if re.search(r"export\s*\*\s*from", src):
            return None
        names = set(re.findall(r"export\s+(?:async\s+)?(?:const|let|var|function\*?|class)\s+([\w$]+)", src))
        for block in re.findall(r"export\s*\{([^}]*)\}", src):
            names |= {part.split(" as ")[-1].strip() for part in block.split(",")}
        return names

    def glimmer(self, name):
        for d in ("app/components", "app/ui-kit", "select-kit/components", "admin/components"):
            for s in JS:
                p = self.front / d / (name + s)
                if p.is_file():
                    return "@glimmer/component" in read(p)
        return False


def settings_of(root):
    found = set()
    for name in ("config/settings.yml", "settings.yml", "settings.yaml"):
        if (root / name).is_file():
            found |= set(re.findall(r"^\s*([a-z][a-z0-9_]+):", read(root / name), re.M))
    return found


def problems(core, root, our_settings):
    found = set()
    known_settings = core.settings | our_settings

    # Old theme components keep their JavaScript inside <script> tags in .html files.
    for f in files(root, (*JS, ".html")):
        src, where = read(f), str(f.relative_to(root))
        for clause, name in IMPORT.findall(src):
            if not re.match(r"(discourse|discourse-common|select-kit|float-kit|truth-helpers|admin)/", name):
                continue
            if name.startswith(("discourse/plugins/", "discourse/theme-")):
                continue
            target = core.module(name)
            if name.startswith("discourse-common/") and name not in core.shims:
                target = None
            if target is None:
                found.add((where, f"imports {name}, which is gone"))
            elif target is not True and "{" in clause:
                exported = core.exports(target)
                for part in clause[clause.index("{") + 1 : clause.rindex("}")].split(","):
                    wanted = part.split(" as ")[0].strip()
                    if wanted and wanted != "default" and exported is not None and wanted not in exported:
                        found.add((where, f"imports {wanted} from {name}, which no longer exports it"))
        for name in re.findall(r"modifyClass(?:Static)?\(\s*[\"']component:([\w/-]+)", src):
            if core.glimmer(name):
                found.add((where, f"changes component:{name} with modifyClass, which is now a Glimmer component"))
        for name in re.findall(r"siteSettings\.([a-z][a-z0-9_]+)\b", src):
            if not {name, name.removesuffix("_map")} & known_settings:
                found.add((where, f"reads the site setting {name}, which is gone"))

    gemfile = read(root / "plugin.rb") if (root / "plugin.rb").is_file() else ""
    own_gems = set(re.findall(r"^\s*gem\s+[\"']([\w.-]+)", gemfile, re.M))
    for f in files(root, (".rb",)):
        src, where = re.sub(r"^\s*#.*$", "", read(f), flags=re.M), str(f.relative_to(root))
        for name in set(re.findall(r"SiteSetting\.([a-z][a-z0-9_]+)\b(?!\s*\()", src)):
            if not {name, name.removesuffix("_map")} & known_settings and not re.search(rf"\b{name}\b", core.setting_methods):
                found.add((where, f"reads the site setting {name}, which is gone"))
        for name in sorted(KNOWN_GEMS - core.gems - own_gems):
            const = "".join(p.capitalize() for p in re.split(r"[-_]", name))
            if re.search(rf"(?<![\w:]){const}(::|\.)", src):
                found.add((where, f"uses the {name} gem, which is gone"))
    return found


KNOWN_GEMS = set()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--core", required=True, type=Path)
    ap.add_argument("--baseline", type=Path)
    ap.add_argument("targets", nargs="+", metavar="NAME=PATH")
    args = ap.parse_args()
    core = Core(args.core)
    base = Core(args.baseline) if args.baseline else None
    # Gems core has dropped: whatever the running version has, plus ones already known to have left.
    KNOWN_GEMS.update({"excon"} | (base.gems if base else set()))

    targets = [(name, Path(path)) for name, _, path in (t.partition("=") for t in args.targets)]
    # Our plugins read each other's settings, so a setting counts if any of them defines it.
    our_settings = set().union(*(settings_of(path) for _, path in targets))

    new = 0
    for name, path in targets:
        now = problems(core, path, our_settings)
        before = problems(base, path, our_settings) if base else set()
        for where, text in sorted(now):
            is_new = (where, text) not in before
            new += is_new
            print(f"{'BREAKS' if is_new else 'already there'}: {name}: {where} {text}")
    print(f"{new} new problem(s) in {len(targets)} plugins and theme components")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
