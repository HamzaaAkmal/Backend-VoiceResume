"""
Data Sanitizer Service
Automatically fixes common validation issues in CV data before RenderCV processing.
Handles phone numbers, dates, URLs, emails, and other fields that might cause validation errors.
"""

import re
import logging
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)


class DataSanitizer:
    """
    Sanitizes and fixes CV data to prevent RenderCV validation errors.
    """
    
    # Common country codes for phone validation
    COUNTRY_CODES = {
        '1': 'US/CA', '44': 'UK', '91': 'IN', '92': 'PK', '86': 'CN',
        '49': 'DE', '33': 'FR', '39': 'IT', '34': 'ES', '81': 'JP',
        '82': 'KR', '61': 'AU', '55': 'BR', '52': 'MX', '7': 'RU',
        '971': 'UAE', '966': 'SA', '20': 'EG', '27': 'ZA', '234': 'NG',
        '254': 'KE', '880': 'BD', '94': 'LK', '977': 'NP', '63': 'PH',
        '84': 'VN', '62': 'ID', '60': 'MY', '65': 'SG', '66': 'TH',
        '31': 'NL', '32': 'BE', '41': 'CH', '43': 'AT', '48': 'PL',
        '90': 'TR', '30': 'GR', '351': 'PT', '353': 'IE', '358': 'FI',
        '46': 'SE', '47': 'NO', '45': 'DK', '420': 'CZ', '36': 'HU',
    }
    
    def __init__(self):
        self.fixes_applied = []
        self.warnings = []
    
    def sanitize_cv_data(self, cv_data: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str], List[str]]:
        """
        Main entry point - sanitizes all CV data.
        
        Returns:
            Tuple of (sanitized_data, fixes_applied, warnings)
        """
        self.fixes_applied = []
        self.warnings = []
        
        sanitized = cv_data.copy()
        
        # Sanitize personal info
        if 'personal_info' in sanitized:
            sanitized['personal_info'] = self._sanitize_personal_info(sanitized['personal_info'])
        
        # Sanitize experiences
        if 'experiences' in sanitized and sanitized['experiences']:
            sanitized['experiences'] = [
                self._sanitize_experience(exp) for exp in sanitized['experiences']
            ]
        
        # Sanitize education
        if 'education' in sanitized and sanitized['education']:
            sanitized['education'] = [
                self._sanitize_education(edu) for edu in sanitized['education']
            ]
        
        # Sanitize projects
        if 'projects' in sanitized and sanitized['projects']:
            sanitized['projects'] = [
                self._sanitize_project(proj) for proj in sanitized['projects']
            ]
        
        # Sanitize skills
        if 'skills' in sanitized:
            sanitized['skills'] = self._sanitize_skills(sanitized['skills'])
        
        # Sanitize summary
        if 'summary' in sanitized:
            sanitized['summary'] = self._sanitize_text(sanitized['summary'], 'summary')
        
        logger.info(f"Data sanitization complete. Fixes applied: {len(self.fixes_applied)}")
        for fix in self.fixes_applied:
            logger.info(f"  - {fix}")
        
        return sanitized, self.fixes_applied, self.warnings
    
    def _sanitize_personal_info(self, info: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize personal information fields."""
        sanitized = info.copy()
        
        # Fix phone number
        if 'phone' in sanitized and sanitized['phone']:
            sanitized['phone'] = self._fix_phone_number(sanitized['phone'])
        
        # Fix email
        if 'email' in sanitized and sanitized['email']:
            sanitized['email'] = self._fix_email(sanitized['email'])
        
        # Fix URLs
        for url_field in ['linkedin', 'github', 'website']:
            if url_field in sanitized and sanitized[url_field]:
                sanitized[url_field] = self._fix_url(sanitized[url_field], url_field)
        
        # Fix name
        if 'name' in sanitized and sanitized['name']:
            sanitized['name'] = self._fix_name(sanitized['name'])
        
        # Fix location
        if 'location' in sanitized and sanitized['location']:
            sanitized['location'] = self._fix_location(sanitized['location'])
        
        # Fix title/position
        if 'title' in sanitized and sanitized['title']:
            sanitized['title'] = self._sanitize_text(sanitized['title'], 'title')
        
        return sanitized
    
    def _fix_phone_number(self, phone: str) -> str:
        """
        Fix common phone number issues:
        - Remove invalid characters
        - Fix country code formatting (e.g., +0xx -> +xx)
        - Ensure proper international format
        - Handle local formats gracefully
        """
        original = phone
        
        # First, normalize by removing spaces, dashes, parentheses
        normalized = re.sub(r'[\s\-\(\)\.]', '', phone)
        
        # Remove all non-digit characters except +
        cleaned = re.sub(r'[^\d+]', '', normalized)
        
        # Handle various formats
        if cleaned.startswith('+0'):
            # Invalid format: +0xxx -> should be +xxx (remove the 0 after +)
            cleaned = '+' + cleaned[2:]
            self.fixes_applied.append(f"Phone: Fixed invalid country code format '{original}' -> '{cleaned}'")
        elif cleaned.startswith('00'):
            # 00xxx format -> +xxx (international dialing prefix)
            cleaned = '+' + cleaned[2:]
            self.fixes_applied.append(f"Phone: Converted 00 prefix to + '{original}' -> '{cleaned}'")
        elif cleaned.startswith('+'):
            # Already has country code, just clean it up
            if original != cleaned:
                self.fixes_applied.append(f"Phone: Cleaned formatting '{original}' -> '{cleaned}'")
        else:
            # Local number - format it nicely but don't warn
            # Common local formats: 0xxx (many countries), just digits
            # Just clean up the formatting, don't add warnings for valid local numbers
            if original != cleaned and cleaned:
                self.fixes_applied.append(f"Phone: Cleaned formatting '{original}' -> '{cleaned}'")
        
        # Ensure we have at least some digits
        digits_only = re.sub(r'[^\d]', '', cleaned)
        if len(digits_only) < 7:
            self.warnings.append(f"Phone '{original}' seems too short (less than 7 digits)")
            return original  # Return original if we can't fix it
        
        # Format with spaces for readability if it's a longer number
        if len(digits_only) >= 10 and cleaned.startswith('+'):
            # International format - keep as is
            return cleaned
        elif len(digits_only) >= 10:
            # Local number with enough digits - return cleaned
            return cleaned
        else:
            # Shorter number - return cleaned
            return cleaned
    
    def _fix_email(self, email: str) -> str:
        """Fix common email issues."""
        original = email
        fixed = email.strip().lower()
        
        # Remove any spaces
        fixed = re.sub(r'\s+', '', fixed)
        
        # Fix common typos - use regex to match END of string only
        typo_fixes = [
            (r'@gmial\.com$', '@gmail.com'),
            (r'@gmal\.com$', '@gmail.com'),
            (r'@gmail\.co$', '@gmail.com'),  # Only if it ENDS with .co
            (r'@gamil\.com$', '@gmail.com'),
            (r'@gnail\.com$', '@gmail.com'),
            (r'@yaho\.com$', '@yahoo.com'),
            (r'@yahooo\.com$', '@yahoo.com'),
            (r'@hotmal\.com$', '@hotmail.com'),
            (r'@hotmai\.com$', '@hotmail.com'),
            (r'@outloo\.com$', '@outlook.com'),
            (r'@outlok\.com$', '@outlook.com'),
        ]
        
        for typo_pattern, correct in typo_fixes:
            if re.search(typo_pattern, fixed):
                fixed = re.sub(typo_pattern, correct, fixed)
                self.fixes_applied.append(f"Email: Fixed typo '{original}' -> '{fixed}'")
                break
        
        # Validate basic email format
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', fixed):
            self.warnings.append(f"Email '{original}' may be invalid")
        
        return fixed
    
    def _fix_url(self, url: str, field_name: str) -> str:
        """Fix common URL issues."""
        original = url
        fixed = url.strip()
        
        # Remove any spaces
        fixed = re.sub(r'\s+', '', fixed)
        
        # Add https:// if missing
        if not fixed.startswith(('http://', 'https://')):
            if fixed.startswith('www.'):
                fixed = 'https://' + fixed
            elif 'linkedin.com' in fixed or 'github.com' in fixed:
                fixed = 'https://' + fixed
            elif field_name == 'linkedin' and not 'linkedin' in fixed.lower():
                # Assume it's a username
                fixed = f'https://linkedin.com/in/{fixed}'
            elif field_name == 'github' and not 'github' in fixed.lower():
                # Assume it's a username
                fixed = f'https://github.com/{fixed}'
        
        if fixed != original:
            self.fixes_applied.append(f"URL ({field_name}): Fixed '{original}' -> '{fixed}'")
        
        return fixed
    
    def _fix_name(self, name: str) -> str:
        """Fix name formatting."""
        original = name
        
        # Trim whitespace
        fixed = ' '.join(name.split())
        
        # Title case if all upper or all lower
        if fixed.isupper() or fixed.islower():
            fixed = fixed.title()
            self.fixes_applied.append(f"Name: Fixed case '{original}' -> '{fixed}'")
        
        return fixed
    
    def _fix_location(self, location: str) -> str:
        """Fix location formatting."""
        original = location
        
        # Trim whitespace
        fixed = ' '.join(location.split())
        
        # Title case city names if needed
        if fixed.isupper():
            fixed = fixed.title()
            self.fixes_applied.append(f"Location: Fixed case '{original}' -> '{fixed}'")
        
        return fixed
    
    def _sanitize_experience(self, exp: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize work experience entry."""
        sanitized = exp.copy()
        
        # Fix dates
        for date_field in ['start_date', 'end_date']:
            if date_field in sanitized and sanitized[date_field]:
                sanitized[date_field] = self._fix_date(sanitized[date_field], f"experience.{date_field}")
        
        # Fix company name
        if 'company' in sanitized and sanitized['company']:
            sanitized['company'] = self._sanitize_text(sanitized['company'], 'company')
        
        # Fix position
        if 'position' in sanitized and sanitized['position']:
            sanitized['position'] = self._sanitize_text(sanitized['position'], 'position')
        
        # Fix highlights
        if 'highlights' in sanitized and sanitized['highlights']:
            sanitized['highlights'] = [
                self._fix_highlight(h) for h in sanitized['highlights'] if h and h.strip()
            ]
        
        return sanitized
    
    def _sanitize_education(self, edu: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize education entry."""
        sanitized = edu.copy()
        
        # Fix dates
        for date_field in ['start_date', 'end_date']:
            if date_field in sanitized and sanitized[date_field]:
                sanitized[date_field] = self._fix_date(sanitized[date_field], f"education.{date_field}")
        
        # Fix GPA
        if 'gpa' in sanitized and sanitized['gpa']:
            sanitized['gpa'] = self._fix_gpa(sanitized['gpa'])
        
        # Fix institution
        if 'institution' in sanitized and sanitized['institution']:
            sanitized['institution'] = self._sanitize_text(sanitized['institution'], 'institution')
        
        # Fix degree
        if 'degree' in sanitized and sanitized['degree']:
            sanitized['degree'] = self._sanitize_text(sanitized['degree'], 'degree')
        
        return sanitized
    
    def _sanitize_project(self, proj: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize project entry."""
        sanitized = proj.copy()
        
        # Fix dates
        for date_field in ['start_date', 'end_date']:
            if date_field in sanitized and sanitized[date_field]:
                sanitized[date_field] = self._fix_date(sanitized[date_field], f"project.{date_field}")
        
        # Fix URL
        if 'url' in sanitized and sanitized['url']:
            sanitized['url'] = self._fix_url(sanitized['url'], 'project_url')
        
        # Fix highlights
        if 'highlights' in sanitized and sanitized['highlights']:
            sanitized['highlights'] = [
                self._fix_highlight(h) for h in sanitized['highlights'] if h and h.strip()
            ]
        
        return sanitized
    
    def _sanitize_skills(self, skills: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize skills section."""
        sanitized = skills.copy()
        
        for skill_type in ['technical', 'soft', 'languages']:
            if skill_type in sanitized and sanitized[skill_type]:
                # Remove empty skills and trim whitespace
                sanitized[skill_type] = [
                    s.strip() for s in sanitized[skill_type] 
                    if s and s.strip()
                ]
                # Remove duplicates while preserving order
                seen = set()
                unique = []
                for skill in sanitized[skill_type]:
                    if skill.lower() not in seen:
                        seen.add(skill.lower())
                        unique.append(skill)
                sanitized[skill_type] = unique
        
        return sanitized
    
    def _fix_date(self, date_str: str, context: str) -> str:
        """
        Fix date formatting issues.
        RenderCV expects dates like: "2020-01", "2020-01-15", "Jan 2020", "present", etc.
        """
        original = date_str
        fixed = date_str.strip()
        
        # Handle "present" variations
        present_variations = ['present', 'current', 'now', 'ongoing', 'today', 'till now', 'till date']
        if fixed.lower() in present_variations:
            if fixed.lower() != 'present':
                self.fixes_applied.append(f"Date ({context}): Normalized '{original}' -> 'present'")
            return 'present'
        
        # Try to parse various date formats
        date_patterns = [
            # YYYY-MM-DD
            (r'^(\d{4})-(\d{1,2})-(\d{1,2})$', lambda m: f"{m.group(1)}-{int(m.group(2)):02d}"),
            # YYYY-MM
            (r'^(\d{4})-(\d{1,2})$', lambda m: f"{m.group(1)}-{int(m.group(2)):02d}"),
            # MM/YYYY or M/YYYY
            (r'^(\d{1,2})/(\d{4})$', lambda m: f"{m.group(2)}-{int(m.group(1)):02d}"),
            # YYYY/MM
            (r'^(\d{4})/(\d{1,2})$', lambda m: f"{m.group(1)}-{int(m.group(2)):02d}"),
            # Month YYYY (Jan 2020, January 2020)
            (r'^([A-Za-z]+)\s+(\d{4})$', lambda m: self._month_name_to_date(m.group(1), m.group(2))),
            # YYYY only
            (r'^(\d{4})$', lambda m: m.group(1)),
        ]
        
        for pattern, formatter in date_patterns:
            match = re.match(pattern, fixed)
            if match:
                try:
                    result = formatter(match)
                    if result and result != original:
                        self.fixes_applied.append(f"Date ({context}): Formatted '{original}' -> '{result}'")
                    return result or fixed
                except:
                    pass
        
        return fixed
    
    def _month_name_to_date(self, month_name: str, year: str) -> str:
        """Convert month name to YYYY-MM format."""
        months = {
            'jan': '01', 'january': '01',
            'feb': '02', 'february': '02',
            'mar': '03', 'march': '03',
            'apr': '04', 'april': '04',
            'may': '05',
            'jun': '06', 'june': '06',
            'jul': '07', 'july': '07',
            'aug': '08', 'august': '08',
            'sep': '09', 'sept': '09', 'september': '09',
            'oct': '10', 'october': '10',
            'nov': '11', 'november': '11',
            'dec': '12', 'december': '12',
        }
        month_num = months.get(month_name.lower())
        if month_num:
            return f"{year}-{month_num}"
        return f"{month_name} {year}"
    
    def _fix_gpa(self, gpa: str) -> str:
        """Fix GPA formatting."""
        original = gpa
        fixed = gpa.strip()
        
        # Remove "GPA:" or "CGPA:" prefix if present
        fixed = re.sub(r'^(c?gpa:?\s*)', '', fixed, flags=re.IGNORECASE)
        
        # Handle different GPA scales
        # Try to extract the numeric value
        match = re.search(r'(\d+\.?\d*)\s*(/\s*\d+\.?\d*)?', fixed)
        if match:
            value = match.group(0)
            if fixed != value and value != original:
                self.fixes_applied.append(f"GPA: Cleaned '{original}' -> '{value}'")
            return value
        
        return fixed
    
    def _fix_highlight(self, highlight: str) -> str:
        """Fix bullet point/highlight text."""
        fixed = highlight.strip()
        
        # Remove leading bullet characters
        fixed = re.sub(r'^[\-\*\•\→\►\▪\▸]\s*', '', fixed)
        
        # Ensure it starts with capital letter
        if fixed and fixed[0].islower():
            fixed = fixed[0].upper() + fixed[1:]
        
        # Remove trailing periods for consistency (RenderCV handles this)
        # fixed = fixed.rstrip('.')
        
        return fixed
    
    def _sanitize_text(self, text: str, context: str) -> str:
        """General text sanitization."""
        if not text:
            return text
        
        # Trim whitespace
        fixed = ' '.join(text.split())
        
        # Remove problematic characters that might break LaTeX
        problematic_chars = {
            '"': '"',
            '"': '"',
            ''': "'",
            ''': "'",
            '–': '-',
            '—': '-',
            '…': '...',
            '\u00a0': ' ',  # Non-breaking space
        }
        
        for char, replacement in problematic_chars.items():
            if char in fixed:
                fixed = fixed.replace(char, replacement)
        
        return fixed


# Convenience function for direct use
def sanitize_cv_data(cv_data: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str], List[str]]:
    """
    Sanitize CV data and return fixed data along with list of fixes applied.
    
    Args:
        cv_data: The CV data dictionary
        
    Returns:
        Tuple of (sanitized_data, fixes_applied, warnings)
    """
    sanitizer = DataSanitizer()
    return sanitizer.sanitize_cv_data(cv_data)
