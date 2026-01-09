"""
YAML Generator - Convert CV data to RenderCV YAML format
"""
from ruamel.yaml import YAML
from io import StringIO
from datetime import datetime
from typing import Dict, Any, List, Optional


class YAMLGenerator:
    """
    Generates RenderCV-compatible YAML from structured CV data
    """
    
    def __init__(self):
        self.yaml = YAML()
        self.yaml.default_flow_style = False
        self.yaml.preserve_quotes = True
        self.yaml.indent(mapping=2, sequence=4, offset=2)
    
    def generate(self, cv_data: Dict[str, Any], one_page: bool = False, 
                 template: str = "engineeringresumes", design_options: Dict = None) -> str:
        """
        Generate YAML content from CV data
        
        Args:
            cv_data: Structured CV data dictionary
            one_page: Whether to optimize for one-page layout
            template: Design template to use
            design_options: Custom design options (colors, fonts, margins, etc.)
            
        Returns:
            YAML string content
        """
        # Build the CV structure
        yaml_structure = {
            'cv': self._build_cv_section(cv_data),
            'design': self._build_design_section(template, one_page, design_options or {})
        }
        
        # Add schema reference comment
        output = StringIO()
        output.write("# yaml-language-server: $schema=https://raw.githubusercontent.com/rendercv/rendercv/refs/tags/v2.2/schema.json\n")
        
        self.yaml.dump(yaml_structure, output)
        return output.getvalue()
    
    def _build_cv_section(self, cv_data: Dict) -> Dict:
        """Build the CV section of YAML"""
        cv = {}
        
        # Handle nested personal_info structure from mobile app
        personal_info = cv_data.get('personal_info', {})
        
        # If personal_info is nested, extract it; otherwise use flat structure
        if personal_info:
            # Mobile app structure
            cv['name'] = personal_info.get('name', 'Your Name')
            
            if personal_info.get('title'):
                cv['headline'] = personal_info.get('title', '')
            
            if personal_info.get('location'):
                cv['location'] = personal_info.get('location')
            
            if personal_info.get('email'):
                cv['email'] = personal_info['email']
            
            if personal_info.get('phone'):
                phone = self._format_phone(personal_info['phone'])
                if phone:
                    cv['phone'] = phone
            
            if personal_info.get('website'):
                cv['website'] = self._format_url(personal_info['website'])
            
            # Social networks from personal_info
            social_networks = []
            if personal_info.get('linkedin'):
                social_networks.append({
                    'network': 'LinkedIn',
                    'username': self._extract_username(personal_info['linkedin'], 'linkedin')
                })
            if personal_info.get('github'):
                social_networks.append({
                    'network': 'GitHub',
                    'username': self._extract_username(personal_info['github'], 'github')
                })
        else:
            # Legacy flat structure
            cv['name'] = cv_data.get('name', cv_data.get('full_name', 'Your Name'))
            
            if cv_data.get('headline') or cv_data.get('title'):
                cv['headline'] = cv_data.get('headline', cv_data.get('title', ''))
            
            if cv_data.get('location'):
                cv['location'] = cv_data.get('location')
            
            if cv_data.get('email'):
                cv['email'] = cv_data['email']
            
            if cv_data.get('phone'):
                phone = self._format_phone(cv_data['phone'])
                if phone:
                    cv['phone'] = phone
            
            if cv_data.get('website') or cv_data.get('portfolio'):
                website = cv_data.get('website', cv_data.get('portfolio', ''))
                if website:
                    cv['website'] = self._format_url(website)
            
            # Social networks from flat structure
            social_networks = []
            if cv_data.get('linkedin'):
                social_networks.append({
                    'network': 'LinkedIn',
                    'username': self._extract_username(cv_data['linkedin'], 'linkedin')
                })
            if cv_data.get('github'):
                social_networks.append({
                    'network': 'GitHub',
                    'username': self._extract_username(cv_data['github'], 'github')
                })
            if cv_data.get('gitlab'):
                social_networks.append({
                    'network': 'GitLab',
                    'username': self._extract_username(cv_data['gitlab'], 'gitlab')
                })
            if cv_data.get('twitter') or cv_data.get('x'):
                social_networks.append({
                    'network': 'X',
                    'username': self._extract_username(cv_data.get('twitter', cv_data.get('x', '')), 'x')
                })
            if cv_data.get('youtube'):
                social_networks.append({
                    'network': 'YouTube',
                    'username': cv_data['youtube']
                })
            if cv_data.get('instagram'):
                social_networks.append({
                    'network': 'Instagram',
                    'username': cv_data['instagram']
                })
        
        if social_networks:
            cv['social_networks'] = social_networks
        
        # Sections
        cv['sections'] = {}
        
        # Summary - check both nested and flat structures
        summary = cv_data.get('summary', cv_data.get('professional_summary', ''))
        if summary:
            if isinstance(summary, str):
                cv['sections']['summary'] = [summary]
            else:
                cv['sections']['summary'] = summary
        
        # Education - handle both 'education' and nested structures
        education_data = cv_data.get('education', [])
        if education_data:
            cv['sections']['education'] = self._build_education(education_data)
        
        # Experience - handle 'experiences' (plural from mobile app) or 'experience'
        exp_data = cv_data.get('experiences', cv_data.get('experience', cv_data.get('work_experience', [])))
        if exp_data:
            cv['sections']['experience'] = self._build_experience(exp_data)
        
        # Projects
        if cv_data.get('projects'):
            cv['sections']['projects'] = self._build_projects(cv_data['projects'])
        
        # Skills
        if cv_data.get('skills'):
            cv['sections']['skills'] = self._build_skills(cv_data['skills'])
        
        # Certifications
        if cv_data.get('certifications'):
            cv['sections']['certifications'] = self._build_certifications(cv_data['certifications'])
        
        # Languages
        if cv_data.get('languages'):
            cv['sections']['languages'] = self._build_languages(cv_data['languages'])
        
        # Achievements/Awards
        if cv_data.get('achievements') or cv_data.get('awards'):
            achievements = cv_data.get('achievements', cv_data.get('awards', []))
            cv['sections']['achievements'] = self._build_achievements(achievements)
        
        return cv
    
    def _build_education(self, education_data: Any) -> List[Dict]:
        """Build education section"""
        if isinstance(education_data, str):
            # Parse single education string
            return [{
                'institution': education_data,
                'area': '',
                'degree': '',
                'highlights': []
            }]
        
        if isinstance(education_data, dict):
            education_data = [education_data]
        
        entries = []
        for edu in education_data:
            if isinstance(edu, str):
                entries.append({
                    'institution': edu,
                    'area': '',
                    'degree': '',
                    'highlights': []
                })
                continue
                
            entry = {
                'institution': edu.get('institution', edu.get('school', edu.get('university', ''))),
                'area': edu.get('area', edu.get('field', edu.get('major', ''))),
                'degree': edu.get('degree', ''),
            }
            
            # Dates - ensure start_date is before end_date
            start_date = None
            end_date = None
            if edu.get('start_date'):
                start_date = self._format_date(edu['start_date'])
            if edu.get('end_date'):
                end_date = self._format_date(edu['end_date'])
            elif edu.get('graduation_date'):
                end_date = self._format_date(edu['graduation_date'])
            
            # Fix date order if needed
            if start_date and end_date and end_date != 'present':
                if start_date > end_date:
                    start_date, end_date = end_date, start_date
            
            if start_date:
                entry['start_date'] = start_date
            if end_date:
                entry['end_date'] = end_date
            
            if edu.get('location'):
                entry['location'] = edu['location']
            
            # Highlights
            highlights = []
            if edu.get('gpa'):
                highlights.append(f"GPA: {edu['gpa']}")
            if edu.get('highlights'):
                if isinstance(edu['highlights'], list):
                    highlights.extend(edu['highlights'])
                else:
                    highlights.append(edu['highlights'])
            if edu.get('achievements'):
                if isinstance(edu['achievements'], list):
                    highlights.extend(edu['achievements'])
                else:
                    highlights.append(edu['achievements'])
            
            if highlights:
                entry['highlights'] = highlights
            
            entries.append(entry)
        
        return entries
    
    def _build_experience(self, experience_data: Any) -> List[Dict]:
        """Build experience section"""
        if isinstance(experience_data, str):
            return [{
                'company': experience_data,
                'position': '',
                'highlights': []
            }]
        
        if isinstance(experience_data, dict):
            experience_data = [experience_data]
        
        entries = []
        for exp in experience_data:
            if isinstance(exp, str):
                entries.append({
                    'company': exp,
                    'position': '',
                    'highlights': []
                })
                continue
            
            entry = {
                'company': exp.get('company', exp.get('employer', exp.get('organization', ''))),
                'position': exp.get('position', exp.get('title', exp.get('role', ''))),
            }
            
            # Dates - ensure start_date is before end_date
            start_date = None
            end_date = None
            if exp.get('start_date'):
                start_date = self._format_date(exp['start_date'])
            if exp.get('end_date'):
                end = exp['end_date']
                end_date = 'present' if str(end).lower() in ['present', 'current', 'now'] else self._format_date(end)
            
            # Fix date order if needed (but not if end_date is 'present')
            if start_date and end_date and end_date != 'present':
                if start_date > end_date:
                    start_date, end_date = end_date, start_date
            
            if start_date:
                entry['start_date'] = start_date
            if end_date:
                entry['end_date'] = end_date
            
            if exp.get('location'):
                entry['location'] = exp['location']
            
            # Highlights/responsibilities - filter out empty entries
            highlights = []
            for key in ['highlights', 'responsibilities', 'achievements', 'bullets', 'description']:
                if exp.get(key):
                    if isinstance(exp[key], list):
                        # Filter out empty strings/None values
                        valid_items = [h for h in exp[key] if h and str(h).strip()]
                        highlights.extend(valid_items)
                    elif str(exp[key]).strip():
                        highlights.append(exp[key])
            
            if highlights:
                entry['highlights'] = highlights
            
            entries.append(entry)
        
        return entries
    
    def _build_projects(self, projects_data: Any) -> List[Dict]:
        """Build projects section"""
        if isinstance(projects_data, str):
            return [{
                'name': projects_data,
                'highlights': []
            }]
        
        if isinstance(projects_data, dict):
            projects_data = [projects_data]
        
        entries = []
        for proj in projects_data:
            if isinstance(proj, str):
                entries.append({'name': proj, 'highlights': []})
                continue
            
            name = proj.get('name', proj.get('title', ''))
            
            # Add link if provided
            if proj.get('url') or proj.get('link'):
                url = proj.get('url', proj.get('link', ''))
                name = f"[{name}]({url})"
            
            entry = {'name': name}
            
            # Dates
            if proj.get('start_date'):
                entry['start_date'] = self._format_date(proj['start_date'])
            if proj.get('end_date'):
                entry['end_date'] = self._format_date(proj['end_date'])
            
            if proj.get('summary') or proj.get('description'):
                entry['summary'] = proj.get('summary', proj.get('description', ''))
            
            # Highlights
            highlights = []
            if proj.get('highlights'):
                if isinstance(proj['highlights'], list):
                    highlights.extend(proj['highlights'])
                else:
                    highlights.append(proj['highlights'])
            if proj.get('technologies'):
                if isinstance(proj['technologies'], list):
                    highlights.append(f"Technologies: {', '.join(proj['technologies'])}")
                else:
                    highlights.append(f"Technologies: {proj['technologies']}")
            
            if highlights:
                entry['highlights'] = highlights
            
            entries.append(entry)
        
        return entries
    
    def _build_skills(self, skills_data: Any) -> List[Dict]:
        """Build skills section"""
        if isinstance(skills_data, str):
            return [{'label': 'Skills', 'details': skills_data}]
        
        if isinstance(skills_data, list):
            # Check if it's a list of strings or dicts
            if skills_data and isinstance(skills_data[0], str):
                return [{'label': 'Skills', 'details': ', '.join(skills_data)}]
            
            entries = []
            for skill in skills_data:
                if isinstance(skill, str):
                    entries.append({'label': 'Skills', 'details': skill})
                elif isinstance(skill, dict):
                    details = skill.get('details', skill.get('skills', skill.get('items', '')))
                    if isinstance(details, list):
                        details = ', '.join(details)
                    
                    # Skip entries with empty details
                    if not details or not str(details).strip():
                        continue
                        
                    entry = {
                        'label': skill.get('label', skill.get('category', skill.get('name', 'Skills'))),
                        'details': details
                    }
                    entries.append(entry)
            return entries
        
        if isinstance(skills_data, dict):
            entries = []
            
            # Handle mobile app structure: {technical: [], soft: [], languages: []}
            if 'technical' in skills_data or 'soft' in skills_data:
                if skills_data.get('technical'):
                    tech_skills = skills_data['technical']
                    if isinstance(tech_skills, list):
                        tech_skills = ', '.join([str(s) for s in tech_skills if s])
                    # Only add if not empty
                    if tech_skills and str(tech_skills).strip():
                        entries.append({'label': 'Technical Skills', 'details': tech_skills})
                
                if skills_data.get('soft'):
                    soft_skills = skills_data['soft']
                    if isinstance(soft_skills, list):
                        soft_skills = ', '.join([str(s) for s in soft_skills if s])
                    # Only add if not empty
                    if soft_skills and str(soft_skills).strip():
                        entries.append({'label': 'Soft Skills', 'details': soft_skills})
                
                if skills_data.get('languages'):
                    lang_skills = skills_data['languages']
                    if isinstance(lang_skills, list):
                        lang_skills = ', '.join([str(s) for s in lang_skills if s])
                    # Only add if not empty
                    if lang_skills and str(lang_skills).strip():
                        entries.append({'label': 'Languages', 'details': lang_skills})
            else:
                # Generic dict structure
                for category, skills in skills_data.items():
                    if isinstance(skills, list):
                        skills = ', '.join([str(s) for s in skills if s])
                    # Only add if not empty
                    if skills and str(skills).strip():
                        entries.append({'label': category, 'details': skills})
            
            return entries
        
        return []
    
    def _build_certifications(self, cert_data: Any) -> List[Dict]:
        """Build certifications section"""
        if isinstance(cert_data, str):
            return [{'name': cert_data}]
        
        if isinstance(cert_data, list):
            entries = []
            for cert in cert_data:
                if isinstance(cert, str):
                    entries.append({'name': cert})
                elif isinstance(cert, dict):
                    entry = {'name': cert.get('name', cert.get('title', ''))}
                    if cert.get('issuer') or cert.get('organization'):
                        entry['summary'] = f"Issued by {cert.get('issuer', cert.get('organization', ''))}"
                    if cert.get('date'):
                        entry['date'] = self._format_date(cert['date'])
                    entries.append(entry)
            return entries
        
        return []
    
    def _build_languages(self, lang_data: Any) -> List[Dict]:
        """Build languages section"""
        if isinstance(lang_data, str):
            return [{'label': 'Languages', 'details': lang_data}]
        
        if isinstance(lang_data, list):
            if lang_data and isinstance(lang_data[0], str):
                return [{'label': 'Languages', 'details': ', '.join(lang_data)}]
            
            entries = []
            for lang in lang_data:
                if isinstance(lang, str):
                    entries.append({'label': lang, 'details': ''})
                elif isinstance(lang, dict):
                    entries.append({
                        'label': lang.get('language', lang.get('name', '')),
                        'details': lang.get('proficiency', lang.get('level', ''))
                    })
            return entries
        
        if isinstance(lang_data, dict):
            entries = []
            for lang, level in lang_data.items():
                entries.append({'label': lang, 'details': level})
            return entries
        
        return []
    
    def _build_achievements(self, achievements_data: Any) -> List[str]:
        """Build achievements section"""
        if isinstance(achievements_data, str):
            return [achievements_data]
        
        if isinstance(achievements_data, list):
            entries = []
            for ach in achievements_data:
                if isinstance(ach, str):
                    entries.append(ach)
                elif isinstance(ach, dict):
                    name = ach.get('name', ach.get('title', ''))
                    desc = ach.get('description', ach.get('details', ''))
                    entries.append(f"{name}: {desc}" if desc else name)
            return entries
        
        return []
    
    def _build_design_section(self, template: str, one_page: bool = False, design_options: Dict = None) -> Dict:
        """Build the design section of YAML compatible with RenderCV 2.2"""
        design_options = design_options or {}
        
        design = {
            'theme': template
        }
        
        # Add colors section (supported in RenderCV 2.2)
        if design_options.get('primary_color'):
            colors = {
                'name': 'rgb(0, 0, 0)',
                'connections': 'rgb(0, 0, 0)',
                'section_titles': design_options['primary_color'],
                'links': design_options['primary_color']
            }
            design['colors'] = colors
        
        # Add page section (supported in RenderCV 2.2)
        page = {
            'size': 'a4',  # Default to A4
            'top_margin': '0.6in',
            'bottom_margin': '0.6in', 
            'left_margin': '0.6in',
            'right_margin': '0.6in'
        }
        
        # Override page size if specified
        if design_options.get('page_size'):
            if design_options['page_size'] == 'letterpaper':
                page['size'] = 'us-letter'
            elif design_options['page_size'] == 'a4paper':
                page['size'] = 'a4'
        
        # Apply custom margins if provided
        if design_options.get('margins'):
            margins = design_options['margins']
            if margins.get('top'):
                page['top_margin'] = f"{margins['top']}in"
            if margins.get('bottom'):
                page['bottom_margin'] = f"{margins['bottom']}in"
            if margins.get('left'):
                page['left_margin'] = f"{margins['left']}in"
            if margins.get('right'):
                page['right_margin'] = f"{margins['right']}in"
        
        # Apply one-page optimization
        if one_page:
            page.update({
                'top_margin': '0.4in',
                'bottom_margin': '0.4in',
                'left_margin': '0.4in', 
                'right_margin': '0.4in'
            })
        
        design['page'] = page
        
        # Add typography section if needed
        typography = {}
        if design_options.get('font'):
            # Note: font family might need to be set differently per theme
            pass  # Skip for now as it's complex
        
        if typography:
            design['typography'] = typography
        
        return design
    
    def _format_date(self, date_value: Any) -> str:
        """Format date to YYYY-MM format"""
        if not date_value:
            return ''
        
        date_str = str(date_value).strip().lower()
        
        # Handle special cases
        if date_str in ['present', 'current', 'now', 'ongoing']:
            return 'present'
        
        # Already in correct format
        if len(date_str) == 7 and '-' in date_str:
            return date_str
        
        # Try to parse various formats
        try:
            # Year only
            if len(date_str) == 4 and date_str.isdigit():
                return f"{date_str}-01"
            
            # Various date formats
            for fmt in ['%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y', '%B %Y', '%b %Y', '%Y/%m']:
                try:
                    dt = datetime.strptime(date_str, fmt)
                    return dt.strftime('%Y-%m')
                except ValueError:
                    continue
        except:
            pass
        
        return date_str
    
    def _format_phone(self, phone: str) -> str:
        """Format phone number for RenderCV (requires international format with +)"""
        if not phone:
            return ''
        
        # Remove all non-digit and non-plus characters
        clean = ''.join(c for c in phone if c.isdigit() or c == '+')
        
        # If it's too short, return empty
        if len(clean) < 7:
            return ''
        
        # FIX: Handle +0xxx invalid format - remove the 0 after +
        if clean.startswith('+0'):
            clean = '+' + clean[2:]
        
        # Format with spaces for international format
        if clean.startswith('+'):
            # Already has country code - format with spaces
            digits = clean[1:]  # Remove +
            if len(digits) >= 10:
                # Format: +XX XXX XXX XXXX or similar
                if len(digits) == 12:  # e.g., +923184120556
                    return f"+{digits[:2]} {digits[2:5]} {digits[5:8]} {digits[8:]}"
                elif len(digits) == 11:  # e.g., +13214567890
                    return f"+{digits[0]} {digits[1:4]} {digits[4:7]} {digits[7:]}"
                elif len(digits) == 10:
                    return f"+{digits[:2]} {digits[2:5]} {digits[5:8]} {digits[8:]}"
                else:
                    return f"+{digits[:3]} {digits[3:6]} {digits[6:9]} {digits[9:]}"
            else:
                return clean
        else:
            # Local number - MUST convert to international format for RenderCV
            # Pakistani numbers: 03xx -> +92 3xx (replace leading 0 with +92)
            if clean.startswith('03') and len(clean) == 11:
                # Pakistani mobile: 03184120556 -> +92 318 412 0556
                return f"+92 {clean[1:4]} {clean[4:7]} {clean[7:]}"
            elif clean.startswith('0') and len(clean) >= 10:
                # Other local format starting with 0 - assume needs country code
                # For now, just format without the leading 0 and add generic +
                # This might need adjustment for other countries
                digits = clean[1:]  # Remove leading 0
                if len(digits) == 10:
                    return f"+{digits[:2]} {digits[2:5]} {digits[5:8]} {digits[8:]}"
                else:
                    return f"+{digits}"
            elif len(clean) == 10:
                # US format without country code
                return f"+1 {clean[:3]} {clean[3:6]} {clean[6:]}"
            elif len(clean) == 11 and clean.startswith('1'):
                # US format with leading 1
                return f"+{clean[0]} {clean[1:4]} {clean[4:7]} {clean[7:]}"
            else:
                # Unknown format - add + and hope for the best
                return f"+{clean}"
    
    def _format_url(self, url: str) -> str:
        """Format URL for RenderCV (needs proper protocol)"""
        if not url:
            return ''
        
        url = url.strip()
        
        # Add https:// if missing
        if not url.startswith('http://') and not url.startswith('https://'):
            url = f"https://{url}"
        
        return url
    
    def _extract_username(self, value: str, platform: str) -> str:
        """Extract username from URL or return as-is"""
        if not value:
            return ''
        
        value = value.strip()
        
        # If it's a URL, extract username
        if 'linkedin.com' in value:
            parts = value.rstrip('/').split('/')
            return parts[-1] if parts else value
        
        if 'github.com' in value:
            parts = value.rstrip('/').split('/')
            return parts[-1] if parts else value
        
        return value
    
    def update_yaml(self, current_yaml: str, updates: Dict) -> str:
        """
        Update existing YAML with new values
        
        Args:
            current_yaml: Current YAML string
            updates: Dictionary of updates to apply
            
        Returns:
            Updated YAML string
        """
        # Parse existing YAML
        yaml_data = self.yaml.load(StringIO(current_yaml))
        
        # Deep merge updates
        yaml_data = self._deep_merge(yaml_data, updates)
        
        # Output updated YAML
        output = StringIO()
        output.write("# yaml-language-server: $schema=https://raw.githubusercontent.com/rendercv/rendercv/refs/tags/v2.2/schema.json\n")
        self.yaml.dump(yaml_data, output)
        
        return output.getvalue()
    
    def _deep_merge(self, base: Dict, update: Dict) -> Dict:
        """Deep merge two dictionaries"""
        result = base.copy()
        
        for key, value in update.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        
        return result
