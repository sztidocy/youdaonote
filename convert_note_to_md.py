import os
import re
import sys
import argparse
import shutil
from bs4 import BeautifulSoup, NavigableString

# Increase recursion depth for deeply nested web-clipped content
sys.setrecursionlimit(10000)

def is_html_content(content):
    """Check if the content looks like HTML."""
    # Basic check for common HTML tags or doctype
    html_patterns = [
        r'<!DOCTYPE html>',
        r'<html',
        r'<div',
        r'<p>',
        r'</p>',
        r'<span',
        r'</span>',
        r'</div'
    ]
    content_snippet = content[:2000].lower()
    for pattern in html_patterns:
        if re.search(pattern, content_snippet):
            return True
    return False

def html_to_markdown(html_content):
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Use a custom approach for simple conversion
    def process_element(element):
        if isinstance(element, NavigableString):
            return str(element)
        
        tag_name = element.name
        if tag_name is None:
            return "".join(process_element(child) for child in element.children)
            
        children_content = "".join(process_element(child) for child in element.children)
        
        if tag_name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            level = int(tag_name[1])
            return f"\n{'#' * level} {children_content.strip()}\n"
        elif tag_name in ['b', 'strong']:
            return f"**{children_content}**"
        elif tag_name in ['i', 'em']:
            return f"*{children_content}*"
        elif tag_name == 'u':
            return f"<u>{children_content}</u>"
        elif tag_name == 'a':
            href = element.get('href', '')
            return f"[{children_content}]({href})"
        elif tag_name == 'img':
            src = element.get('src', '')
            alt = element.get('alt', '')
            return f"![{alt}]({src})"
        elif tag_name == 'ul':
            return f"\n{children_content}\n"
        elif tag_name == 'ol':
            return f"\n{children_content}\n"
        elif tag_name == 'li':
            parent = element.parent
            if parent and parent.name == 'ol':
                try:
                    index = list(parent.find_all('li', recursive=False)).index(element) + 1
                except ValueError:
                    index = 1
                return f"{index}. {children_content.strip()}\n"
            else:
                return f"- {children_content.strip()}\n"
        elif tag_name == 'blockquote':
            return f"\n> {children_content.strip()}\n"
        elif tag_name == 'code':
            return f"`{children_content}`"
        elif tag_name == 'pre':
            return f"\n```\n{children_content.strip()}\n```\n"
        elif tag_name == 'p':
            return f"\n{children_content}\n"
        elif tag_name == 'div':
            return f"\n{children_content}"
        elif tag_name == 'br':
            return "\n"
        elif tag_name == 'span':
            return children_content
        else:
            return children_content

    markdown = process_element(soup)
    
    # Clean up multiple newlines
    markdown = re.sub(r'\n{3,}', '\n\n', markdown)
    return markdown.strip()

def convert_all_notes(root_dir, archive_dir=None):
    if not os.path.isdir(root_dir):
        print(f"Error: {root_dir} is not a valid directory.")
        return

    if archive_dir:
        os.makedirs(archive_dir, exist_ok=True)
        print(f"Original files will be archived to: {archive_dir}")

    for dirpath, dirnames, filenames in os.walk(root_dir):
        # Skip archive directory if it's inside root_dir
        if archive_dir and os.path.abspath(dirpath).startswith(os.path.abspath(archive_dir)):
            continue

        for filename in filenames:
            file_path = os.path.join(dirpath, filename)
            
            # Skip hidden files
            if filename.startswith('.'):
                continue

            should_convert = False
            if filename.endswith('.note'):
                should_convert = True
            elif '.' not in filename: # No extension
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read(4096) # Read first 4KB to check
                        if is_html_content(content):
                            should_convert = True
                except Exception:
                    pass

            if should_convert:
                md_path = os.path.splitext(file_path)[0] + '.md'
                if not md_path.endswith('.md'):
                    md_path += '.md'
                
                print(f"Converting: {file_path} -> {md_path}")
                
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                        content = f.read()
                    
                    markdown_content = html_to_markdown(content)
                    
                    with open(md_path, 'w', encoding='utf-8') as f:
                        f.write(markdown_content)
                    
                    # Archive original file if archive_dir is provided
                    if archive_dir:
                        # Maintain directory structure in archive
                        relative_path = os.path.relpath(file_path, root_dir)
                        archive_target = os.path.join(archive_dir, relative_path)
                        os.makedirs(os.path.dirname(archive_target), exist_ok=True)
                        shutil.move(file_path, archive_target)
                        print(f"Archived: {file_path} -> {archive_target}")
                        
                except Exception as e:
                    print(f"Error converting {file_path}: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Convert .note (HTML) and extensionless HTML files to .md (Markdown)")
    parser.add_argument("directory", nargs="?", default=".", help="Target directory to process (default: current directory)")
    parser.add_argument("--archive", help="Directory to move original files after conversion")
    args = parser.parse_args()
    
    target_dir = os.path.abspath(args.directory)
    archive_dir = os.path.abspath(args.archive) if args.archive else None
    
    print(f"Starting conversion in: {target_dir}")
    convert_all_notes(target_dir, archive_dir)
