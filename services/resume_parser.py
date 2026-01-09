"""
Premium+ Services - Resume Parser Service
Parses PDF and Word documents to extract resume data
"""
import os
import io
import re
from typing import Dict, Any, Optional


class ResumeParserService:
    """Service for parsing resume files (PDF, DOCX, DOC)"""
    
    def __init__(self, groq_service):
        self.groq_service = groq_service
    
    def parse_pdf(self, file_path: str) -> Dict[str, Any]:
        """
        Parse a PDF resume file
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Dictionary with extracted text and parsed data
        """
        try:
            import PyPDF2
            
            text = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
            
            if not text.strip():
                return {
                    'success': False,
                    'error': 'Could not extract text from PDF. The file may be image-based.'
                }
            
            return {
                'success': True,
                'raw_text': text,
                'file_type': 'pdf'
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to parse PDF: {str(e)}'
            }
    
    def parse_docx(self, file_path: str) -> Dict[str, Any]:
        """
        Parse a DOCX resume file
        
        Args:
            file_path: Path to DOCX file
            
        Returns:
            Dictionary with extracted text
        """
        try:
            from docx import Document
            
            doc = Document(file_path)
            text = ""
            
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            
            # Also extract from tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        text += cell.text + " "
                    text += "\n"
            
            if not text.strip():
                return {
                    'success': False,
                    'error': 'Could not extract text from document.'
                }
            
            return {
                'success': True,
                'raw_text': text,
                'file_type': 'docx'
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to parse DOCX: {str(e)}'
            }
    
    def parse_file(self, file_path: str) -> Dict[str, Any]:
        """
        Parse resume file based on extension
        
        Args:
            file_path: Path to resume file
            
        Returns:
            Dictionary with extracted text and parsed data
        """
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext == '.pdf':
            return self.parse_pdf(file_path)
        elif ext in ['.docx', '.doc']:
            return self.parse_docx(file_path)
        else:
            return {
                'success': False,
                'error': f'Unsupported file format: {ext}. Please use PDF or DOCX.'
            }
    
    def extract_structured_data(self, raw_text: str) -> Dict[str, Any]:
        """
        Use LLM to extract structured resume data from raw text
        
        Args:
            raw_text: Raw text extracted from resume file
            
        Returns:
            Structured resume data
        """
        system_prompt = "You are a JSON extraction engine. Output only valid JSON, no explanations."
        
        user_prompt = f"""Parse this resume into JSON. Output ONLY the JSON object, no other text.

Map content to standard sections. Extract all information accurately.

Output format:
{{
    "personal_info": {{
        "name": "",
        "title": "",
        "email": "",
        "phone": "",
        "location": "",
        "linkedin": "",
        "github": "",
        "website": ""
    }},
    "summary": "",
    "education": [
        {{
            "institution": "",
            "degree": "",
            "area": "",
            "location": "",
            "start_date": "YYYY-MM",
            "end_date": "YYYY-MM",
            "gpa": "",
            "highlights": []
        }}
    ],
    "experiences": [
        {{
            "company": "",
            "position": "",
            "location": "",
            "start_date": "YYYY-MM",
            "end_date": "YYYY-MM or Present",
            "highlights": []
        }}
    ],
    "projects": [
        {{
            "name": "",
            "description": "",
            "url": "",
            "start_date": "",
            "end_date": "",
            "highlights": []
        }}
    ],
    "skills": {{
        "technical": [],
        "soft": [],
        "languages": []
    }}
}}

Rules:
- Use "" for missing text fields, [] for missing arrays
- Format dates as "YYYY-MM" (e.g., "2020-09")
- Use "Present" for current positions
- Extract ALL experiences, education, and projects mentioned
- Preserve bullet points as highlights arrays
- Extract LinkedIn, GitHub, and website URLs if present

Resume to parse:
{raw_text}"""

        try:
            response = self.groq_service.chat_completion(
                messages=[{"role": "user", "content": user_prompt}],
                system_prompt=system_prompt,
                temperature=0.1,
                max_tokens=4000
            )
            
            # Clean up response
            response = response.strip()
            if response.startswith('```'):
                response = response.split('```')[1]
                if response.startswith('json'):
                    response = response[4:]
            response = response.strip()
            
            import json
            parsed_data = json.loads(response)
            
            # Add IDs to arrays if not present
            for i, edu in enumerate(parsed_data.get('education', [])):
                if 'id' not in edu:
                    edu['id'] = str(i + 1)
            
            for i, exp in enumerate(parsed_data.get('experiences', [])):
                if 'id' not in exp:
                    exp['id'] = str(i + 1)
            
            for i, proj in enumerate(parsed_data.get('projects', [])):
                if 'id' not in proj:
                    proj['id'] = str(i + 1)
            
            return {
                'success': True,
                'data': parsed_data
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to extract structured data: {str(e)}'
            }
    
    def parse_and_extract(self, file_path: str) -> Dict[str, Any]:
        """
        Complete parsing pipeline: parse file and extract structured data
        
        Args:
            file_path: Path to resume file
            
        Returns:
            Dictionary with parsed and structured resume data
        """
        # First, parse the file
        parse_result = self.parse_file(file_path)
        
        if not parse_result['success']:
            return parse_result
        
        # Then extract structured data
        extract_result = self.extract_structured_data(parse_result['raw_text'])
        
        if not extract_result['success']:
            return extract_result
        
        return {
            'success': True,
            'raw_text': parse_result['raw_text'],
            'file_type': parse_result['file_type'],
            'data': extract_result['data']
        }
