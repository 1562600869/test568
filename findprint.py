#!/usr/bin/env python3
import argparse
import ast
import io
import json
import os
import sys
import tokenize


def get_comment_ranges(source):
    comment_ranges = []
    try:
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        for tok in tokens:
            if tok.type == tokenize.COMMENT:
                start_row, start_col = tok.start
                end_row, end_col = tok.end
                comment_ranges.append((start_row, start_col, end_row, end_col))
    except (tokenize.TokenizeError, SyntaxError):
        pass
    return comment_ranges


def is_in_comment(node, comment_ranges):
    if not comment_ranges:
        return False
    node_line = node.lineno
    node_col = node.col_offset
    for start_row, start_col, end_row, end_col in comment_ranges:
        if start_row == end_row == node_line:
            if node_col >= start_col:
                return True
        elif start_row <= node_line <= end_row:
            if node_line == start_row and node_col >= start_col:
                return True
            if node_line == end_row and node_col <= end_col:
                return True
            if start_row < node_line < end_row:
                return True
    return False


def get_whitelist_set(whitelist):
    result = set()
    if not whitelist:
        return result
    for item in whitelist:
        try:
            tree = ast.parse(item)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'print':
                    result.add(ast.dump(node))
        except SyntaxError:
            pass
    return result


def find_print_in_file(filepath, ignore_comments, whitelist_set):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            source = f.read()
    except (UnicodeDecodeError, IOError):
        return []

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    comment_ranges = get_comment_ranges(source) if ignore_comments else []

    matches = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'print':
            if ignore_comments and is_in_comment(node, comment_ranges):
                continue
            if whitelist_set:
                node_dump = ast.dump(node)
                if node_dump in whitelist_set:
                    continue
            content = ast.get_source_segment(source, node)
            matches.append({
                'file': filepath,
                'line': node.lineno,
                'content': content if content else f'print(...) at line {node.lineno}'
            })
    return matches


def scan_directory(directory, ignore_comments, whitelist_set):
    results = []
    for root, _, files in os.walk(directory):
        for filename in files:
            if filename.endswith('.py'):
                filepath = os.path.join(root, filename)
                results.extend(find_print_in_file(filepath, ignore_comments, whitelist_set))
    return results


def format_output(results, fmt):
    if fmt == 'json':
        return json.dumps(results, indent=2, ensure_ascii=False)
    else:
        lines = []
        for r in results:
            lines.append(f"{r['file']}:{r['line']}: {r['content']}")
        return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description='Scan Python files for print statements')
    parser.add_argument('--dir', required=True, help='Directory to scan')
    parser.add_argument('--ignore-comments', action='store_true', help='Ignore print statements in comments')
    parser.add_argument('--whitelist', action='append', help='Whitelist specific print statements (can be used multiple times)')
    parser.add_argument('--format', dest='fmt', default='text', choices=['text', 'json'], help='Output format')
    args = parser.parse_args()

    if not os.path.isdir(args.dir):
        print(f"Error: {args.dir} is not a valid directory", file=sys.stderr)
        sys.exit(1)

    whitelist_set = get_whitelist_set(args.whitelist)
    results = scan_directory(args.dir, args.ignore_comments, whitelist_set)
    print(format_output(results, args.fmt))


if __name__ == '__main__':
    main()
