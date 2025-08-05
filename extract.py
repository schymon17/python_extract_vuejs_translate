import os
import re
import json
from collections import defaultdict

# Matches $t('a.b.c'), this.$t("a.b.c"), or i18n.t(`a.b.c`)
TRANSLATION_CALL_RE = re.compile(
    r"""(?x)
    (?:\bthis\.\$t|\$t|i18n\.t)      # function name
    \s*\(\s*
    (?P<quote>['"`])                 # opening quote
    (?P<key>[^'"`]+?)                # key inside quotes (no interpolation)
    (?P=quote)                       # closing quote
    """,
    re.DOTALL,
)

def find_i18n_keys(root_dir):
    per_file_keys = defaultdict(set)

    for subdir, _, files in os.walk(root_dir):
        for filename in files:
            if filename.endswith((".vue", ".js", ".ts")):
                path = os.path.join(subdir, filename)
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        content = f.read()
                except (UnicodeDecodeError, OSError):
                    continue

                for m in TRANSLATION_CALL_RE.finditer(content):
                    key = m.group("key").strip()
                    if key:
                        per_file_keys[path].add(key)

    per_file = {
        path: [k.split(".") for k in sorted(keys)]
        for path, keys in per_file_keys.items()
        if keys
    }

    def add_path(tree: dict, segments: list[str]):
        cur = tree
        for i, seg in enumerate(segments):
            if seg not in cur or not isinstance(cur[seg], dict):
                cur[seg] = {}
            cur = cur[seg]

            if i == len(segments) - 1:
                cur["__leaf__"] = True

    key_tree: dict = {}
    for _, split_lists in per_file.items():
        for segs in split_lists:
            if segs:
                add_path(key_tree, segs)

    return per_file, key_tree

def convert_to_php_array(tree, path=None, indent=0):
    if path is None:
        path = []
    lines = []
    pad = "  " * indent
    lines.append(pad + "[")

    for key, value in tree.items():
        if key == "__leaf__":
            continue
        new_path = path + [key]
        if isinstance(value, dict):
            if "__leaf__" in value and len(value) == 1:
                # It's a leaf node
                key_str = "_".join(new_path)
                lines.append(f'{pad}  \'{key}\' => \'{key_str}\',')
            else:
                # Nested array
                nested = convert_to_php_array(value, new_path, indent + 1)
                lines.append(f'{pad}  \'{key}\' => {nested},')
    lines.append(pad + "]")
    return "\n".join(lines)

if __name__ == "__main__":
    root = "./src"  # change to your project root
    per_file, key_tree = find_i18n_keys(root)

     # Save per-file keys
    with open("per_file_keys.json", "w", encoding="utf-8") as f:
        json.dump(per_file, f, indent=2, ensure_ascii=False)

    # Save nested tree
    with open("nested_key_tree.json", "w", encoding="utf-8") as f:
        json.dump(key_tree, f, indent=2, ensure_ascii=False)

    print("✅ Exported:")
    print(" - per_file_keys.json")
    print(" - nested_key_tree.json")

    php_array = convert_to_php_array(key_tree)

    with open("nested_key_tree.php", "w", encoding="utf-8") as f:
        f.write("<?php\n\nreturn " + php_array + ";\n")