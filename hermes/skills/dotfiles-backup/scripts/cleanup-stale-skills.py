#!/usr/bin/env python3
"""清理 ~/dotfiles/hermes/skills 中已从 ~/.hermes/skills 移除的陈旧技能副本。

用法: python3 cleanup-stale-skills.py [--dry-run]
只处理 hermes/skills 下的陈旧 SKILL.md 目录：git rm -r --cached + rm -rf，并清理空父目录。
"""
import os, shutil, subprocess, sys

base = os.path.expanduser('~/.hermes/skills')
repo = os.path.expanduser('~/dotfiles')
dst = os.path.join(repo, 'hermes/skills')
dry = '--dry-run' in sys.argv


def skills(p):
    out = set()
    for root, dirs, files in os.walk(p):
        if 'SKILL.md' in files:
            out.add(os.path.relpath(root, p))
        dirs[:] = [x for x in dirs if not x.startswith('.') and x not in ('node_modules', '__pycache__')]
    return out


stale = sorted(skills(dst) - skills(base))
if not stale:
    print('no stale skills')
    sys.exit(0)

for rel in stale:
    print(('DRY ' if dry else 'DEL ') + rel)
    if dry:
        continue
    target = os.path.join(dst, rel)
    subprocess.run(['git', 'rm', '-r', '--cached', '-q', '--',
                    os.path.join('hermes/skills', rel)], cwd=repo, check=False)
    if os.path.isdir(target):
        shutil.rmtree(target)
    parent = os.path.dirname(target)
    while parent.startswith(dst) and parent != dst:
        try:
            os.rmdir(parent)
        except OSError:
            break
        parent = os.path.dirname(parent)

print(f"{len(stale)} stale skill copies {'would be ' if dry else ''}removed")
