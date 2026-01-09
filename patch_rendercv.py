"""Patch rendercv to fix Font Awesome 6 bug"""

file_path = 'C:/Users/Hamza/Desktop/DSA Task/neutts-air/venv/Lib/site-packages/rendercv/themes/options.py'

with open(file_path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find and fix the problematic line
for i, line in enumerate(lines):
    if 'available_font_families.remove("Font Awesome 6")' in line and 'if' not in line:
        indent = len(line) - len(line.lstrip())
        lines[i] = ' ' * indent + 'if "Font Awesome 6" in available_font_families:\n'
        lines.insert(i + 1, ' ' * (indent + 4) + 'available_font_families.remove("Font Awesome 6")\n')
        break

with open(file_path, 'w', encoding='utf-8') as f:
    f.writelines(lines)

print('Patch applied successfully!')
