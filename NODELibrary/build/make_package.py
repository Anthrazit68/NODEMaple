"""Build the download package of a release (contract 5.5).

Usage:  python NODELibrary/build/make_package.py v1.8.1 [output folder]

Takes the files from the Git tag, with the real workbooks (Git LFS), and
writes NODEMaple-<tag>.zip and its .sha256 file. Default output folder:
NODEMaple_release_<tag> next to the project folder. Not included: editor and
Git settings, log files and the reference PDFs in Examples.
"""
import hashlib
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEXT = (".py", ".md", ".mm", ".ps1", ".txt", ".mpl", ".cmd")


def git(*args, data=None):
    return subprocess.run(["git", "-C", ROOT, *args], input=data,
                          stdout=subprocess.PIPE, check=True).stdout


def skip(name):
    return (name.startswith((".vscode/", ".git")) or name.endswith(".log")
            or (name.startswith("Examples/") and name.endswith(".pdf")))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    tag = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(ROOT), "NODEMaple_release_" + tag)
    target = os.path.join(out, "NODEMaple-%s.zip" % tag)
    if os.path.exists(target):
        sys.exit("exists already, not overwritten: " + target)
    names = git("ls-tree", "-r", "-z", "--name-only", tag).decode().split("\0")[:-1]
    names = [n for n in names if not skip(n)]
    os.makedirs(out, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in names:
            data = git("cat-file", "blob", "%s:%s" % (tag, name))
            lfs = re.match(rb"version https://git-lfs.*?oid sha256:(\w+)", data, re.S)
            if lfs:
                data = git("lfs", "smudge", data=data)
                if hashlib.sha256(data).hexdigest() != lfs[1].decode():
                    sys.exit("workbook not available: " + name)
            elif name.endswith(TEXT) or name.endswith("LICENSE"):
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            z.writestr("NODEMaple-%s/%s" % (tag, name), data)
    with zipfile.ZipFile(target) as z:
        if z.testzip():
            sys.exit("damaged package: " + target)
    with open(target, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(target + ".sha256", "w", newline="\n") as f:
        f.write("%s  %s\n" % (digest, os.path.basename(target)))
    print("%s: %d files, %.0f MB" % (target, len(names), os.path.getsize(target) / 1e6))


if __name__ == "__main__":
    main()
