"""
CV Renderer - Generate PDFs using RenderCV in multiple templates
"""
import os
import sys
import uuid
import subprocess
import tempfile
import shutil
from typing import List, Dict, Any, Optional


class CVRenderer:
    """
    Renders CV YAML to PDF using RenderCV with multiple templates
    """
    
    TEMPLATES = [
        'classic',
        'sb2nov', 
        'moderncv',
        'engineeringresumes'
    ]
    
    def __init__(self):
        self.temp_dir = tempfile.mkdtemp(prefix='rendercv_')
    
    def generate_preview(self, yaml_content: str, template: str = 'classic') -> Dict[str, Any]:
        """
        Generate a preview of the CV
        
        Args:
            yaml_content: YAML content string
            template: Template to use for preview
            
        Returns:
            Dict with preview data (HTML, status, errors)
        """
        try:
            # Update template in YAML
            yaml_content = self._set_template(yaml_content, template)
            
            # Create unique temp directory for this render
            render_temp_dir = tempfile.mkdtemp(prefix='rendercv_preview_')
            
            # Create temp file
            yaml_path = os.path.join(render_temp_dir, 'cv.yaml')
            with open(yaml_path, 'w', encoding='utf-8') as f:
                f.write(yaml_content)
            
            # Generate using rendercv
            result = subprocess.run(
                [sys.executable, '-m', 'rendercv', 'render', yaml_path],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=render_temp_dir,
                encoding='utf-8',
                errors='replace'
            )
            
            if result.returncode != 0:
                shutil.rmtree(render_temp_dir, ignore_errors=True)
                return {
                    'success': False,
                    'error': result.stderr or 'Rendering failed',
                    'html': None
                }
            
            # Find generated HTML file - search recursively
            html_file = None
            for root, dirs, files in os.walk(render_temp_dir):
                for file in files:
                    if file.endswith('.html'):
                        html_file = os.path.join(root, file)
                        break
                if html_file:
                    break
            
            if html_file and os.path.exists(html_file):
                with open(html_file, 'r', encoding='utf-8') as f:
                    html_content = f.read()
                shutil.rmtree(render_temp_dir, ignore_errors=True)
                return {
                    'success': True,
                    'html': html_content,
                    'error': None
                }
            
            shutil.rmtree(render_temp_dir, ignore_errors=True)
            return {
                'success': True,
                'html': '<p>Preview generated. PDF available for download.</p>',
                'error': None
            }
            
        except subprocess.TimeoutExpired:
            return {
                'success': False,
                'error': 'Rendering timed out',
                'html': None
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'html': None
            }
    
    def generate_pdf(self, yaml_content: str, output_path: str, 
                    template: str = 'classic') -> Optional[str]:
        """
        Generate a single PDF with specified template
        
        Args:
            yaml_content: YAML content string
            output_path: Where to save the PDF
            template: Template to use
            
        Returns:
            Path to generated PDF or None if failed
        """
        result = self.generate_pdf_with_thumbnail(yaml_content, output_path, template)
        if result:
            return result.get('pdf_path')
        return None
    
    def generate_pdf_with_thumbnail(self, yaml_content: str, output_path: str, 
                    template: str = 'classic') -> Optional[Dict[str, Any]]:
        """
        Generate a single PDF with specified template and capture thumbnail
        
        Args:
            yaml_content: YAML content string
            output_path: Where to save the PDF
            template: Template to use
            
        Returns:
            Dict with pdf_path and thumbnail_path or None if failed
        """
        try:
            # Update template in YAML
            yaml_content = self._set_template(yaml_content, template)
            
            # Create a unique temp directory for this render to avoid conflicts
            render_temp_dir = tempfile.mkdtemp(prefix=f'rendercv_{template}_')
            
            # Create temp YAML file
            yaml_path = os.path.join(render_temp_dir, 'cv.yaml')
            with open(yaml_path, 'w', encoding='utf-8') as f:
                f.write(yaml_content)
            
            print(f"[DEBUG] Running RenderCV for template: {template}")
            print(f"[DEBUG] YAML path: {yaml_path}")
            print(f"[DEBUG] Render temp dir: {render_temp_dir}")
            
            # RenderCV creates 'rendercv_output' folder in the current working directory
            result = subprocess.run(
                [sys.executable, '-m', 'rendercv', 'render', yaml_path],
                capture_output=True,
                text=True,
                timeout=120,
                cwd=render_temp_dir,
                encoding='utf-8',
                errors='replace'
            )
            
            print(f"[DEBUG] Return code: {result.returncode}")
            if result.stdout:
                print(f"[DEBUG] stdout: {result.stdout[:500]}")
            
            if result.returncode != 0:
                print(f"\n{'='*60}")
                print(f"❌ RenderCV FAILED for template: {template}")
                print(f"{'='*60}")
                print(f"Return code: {result.returncode}")
                print(f"\n--- STDOUT ---")
                print(result.stdout if result.stdout else "(empty)")
                print(f"\n--- STDERR ---")
                print(result.stderr if result.stderr else "(empty)")
                print(f"{'='*60}\n")
                shutil.rmtree(render_temp_dir, ignore_errors=True)
                return None
            
            # Find and copy PDF and PNG - RenderCV creates 'rendercv_output' in cwd
            print(f"[DEBUG] Searching for PDF in: {render_temp_dir}")
            pdf_path = None
            thumbnail_path = None
            
            for root, dirs, files in os.walk(render_temp_dir):
                pdf_files = [f for f in files if f.endswith('.pdf')]
                png_files = [f for f in files if f.endswith('.png')]
                if pdf_files:
                    print(f"[DEBUG] Found PDFs in {root}: {pdf_files}")
                if png_files:
                    print(f"[DEBUG] Found PNGs in {root}: {png_files}")
                
                for file in files:
                    if file.endswith('.pdf') and not pdf_path:
                        src_path = os.path.join(root, file)
                        print(f"[DEBUG] Copying PDF: {src_path} -> {output_path}")
                        shutil.copy2(src_path, output_path)
                        pdf_path = output_path
                    
                    # Copy the first PNG as thumbnail (usually CV_1.png)
                    if file.endswith('.png') and not thumbnail_path:
                        src_png = os.path.join(root, file)
                        # Create thumbnail path based on output_path
                        thumb_output = output_path.replace('.pdf', '_thumb.png')
                        print(f"[DEBUG] Copying thumbnail: {src_png} -> {thumb_output}")
                        shutil.copy2(src_png, thumb_output)
                        thumbnail_path = thumb_output
            
            if pdf_path:
                shutil.rmtree(render_temp_dir, ignore_errors=True)
                return {
                    'pdf_path': pdf_path,
                    'thumbnail_path': thumbnail_path
                }
            
            print(f"[DEBUG] No PDF found in {render_temp_dir}")
            # List all contents for debugging
            for root, dirs, files in os.walk(render_temp_dir):
                print(f"[DEBUG] Contents of {root}: dirs={dirs}, files={files}")
            shutil.rmtree(render_temp_dir, ignore_errors=True)
            return None
            
        except Exception as e:
            print(f"PDF generation error: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def generate_all_templates(self, yaml_content: str, output_dir: str) -> List[str]:
        """
        Generate CV in all available templates
        
        Args:
            yaml_content: YAML content string
            output_dir: Directory to save PDFs
            
        Returns:
            List of paths to generated PDFs
        """
        os.makedirs(output_dir, exist_ok=True)
        generated_files = []
        
        # Extract name from YAML for filename
        name = self._extract_name(yaml_content)
        safe_name = "".join(c for c in name if c.isalnum() or c in ' _-').strip()
        safe_name = safe_name.replace(' ', '_') or 'CV'
        
        for template in self.TEMPLATES:
            output_path = os.path.join(output_dir, f'{safe_name}_{template}.pdf')
            result = self.generate_pdf(yaml_content, output_path, template)
            
            if result:
                generated_files.append(result)
                print(f"✓ Generated {template} template")
            else:
                print(f"✗ Failed to generate {template} template")
        
        # Also generate supporting files
        self._generate_supporting_files(yaml_content, output_dir, safe_name)
        
        return generated_files
    
    def _generate_supporting_files(self, yaml_content: str, output_dir: str, name: str):
        """Generate additional files (YAML, Markdown, HTML)"""
        
        # Save YAML
        yaml_path = os.path.join(output_dir, f'{name}.yaml')
        with open(yaml_path, 'w', encoding='utf-8') as f:
            f.write(yaml_content)
        
        # Try to generate MD and HTML
        try:
            render_temp_dir = tempfile.mkdtemp(prefix='rendercv_support_')
            yaml_file = os.path.join(render_temp_dir, 'cv.yaml')
            with open(yaml_file, 'w', encoding='utf-8') as f:
                f.write(yaml_content)
            
            subprocess.run(
                [sys.executable, '-m', 'rendercv', 'render', yaml_file],
                capture_output=True,
                timeout=60,
                cwd=render_temp_dir,
                encoding='utf-8',
                errors='replace'
            )
            
            # Search recursively for generated files
            for root, dirs, files in os.walk(render_temp_dir):
                for file in files:
                    if file.endswith(('.md', '.html', '.typ')):
                        ext = os.path.splitext(file)[1]
                        shutil.copy2(
                            os.path.join(root, file),
                            os.path.join(output_dir, f'{name}{ext}')
                        )
            shutil.rmtree(render_temp_dir, ignore_errors=True)
        except:
            pass
    
    def _set_template(self, yaml_content: str, template: str) -> str:
        """Update the template in YAML content"""
        import re
        
        # Replace theme line
        pattern = r"theme:\s*\w+"
        replacement = f"theme: {template}"
        
        if re.search(pattern, yaml_content):
            return re.sub(pattern, replacement, yaml_content)
        
        # If no theme found, add it after design:
        if 'design:' in yaml_content:
            return yaml_content.replace('design:', f'design:\n  theme: {template}')
        
        return yaml_content
    
    def _extract_name(self, yaml_content: str) -> str:
        """Extract name from YAML content"""
        import re
        
        match = re.search(r"name:\s*(.+)", yaml_content)
        if match:
            return match.group(1).strip()
        return "Resume"
    
    def cleanup(self):
        """Clean up temporary files"""
        try:
            shutil.rmtree(self.temp_dir, ignore_errors=True)
        except:
            pass
    
    def __del__(self):
        self.cleanup()
