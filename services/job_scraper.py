"""
Premium+ Services - Job Scraping Service
Uses Exa AI to scrape job descriptions from various platforms
"""
import os
from exa_py import Exa
from typing import Optional, Dict, Any
import re
import hashlib


class JobScraperService:
    """Service for scraping job descriptions from URLs using Exa AI"""
    
    def __init__(self, api_key: str):
        self.exa = Exa(api_key)
        self.supported_sources = ['linkedin', 'upwork', 'google', 'indeed', 'glassdoor', 'other']
    
    def detect_source(self, url: str) -> str:
        """Detect the job platform from URL"""
        url_lower = url.lower()
        
        if 'linkedin.com' in url_lower:
            return 'linkedin'
        elif 'upwork.com' in url_lower:
            return 'upwork'
        elif 'google.com/jobs' in url_lower or 'careers.google.com' in url_lower:
            return 'google'
        elif 'indeed.com' in url_lower:
            return 'indeed'
        elif 'glassdoor.com' in url_lower:
            return 'glassdoor'
        else:
            return 'other'
    
    def get_url_hash(self, url: str) -> str:
        """Generate SHA-256 hash of URL for caching"""
        return hashlib.sha256(url.encode()).hexdigest()
    
    def scrape_job_url(self, url: str) -> Dict[str, Any]:
        """
        Scrape job description from URL using Exa AI
        
        Args:
            url: Job posting URL
            
        Returns:
            Dictionary containing scraped job data
        """
        try:
            # Use Exa to scrape the content
            result = self.exa.get_contents([url], text=True)
            
            if not result.results:
                return {
                    'success': False,
                    'error': 'No content found at the provided URL'
                }
            
            res = result.results[0]
            
            # Extract job information
            job_data = {
                'success': True,
                'url': res.url,
                'title': res.title or self._extract_title(res.text),
                'company': self._extract_company(res.text, res.title),
                'description': res.text,
                'source': self.detect_source(url),
                'url_hash': self.get_url_hash(url)
            }
            
            return job_data
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def _extract_title(self, text: str) -> str:
        """Extract job title from text content"""
        lines = text.strip().split('\n')
        for line in lines[:5]:
            line = line.strip()
            if len(line) > 5 and len(line) < 100:
                return line
        return "Job Position"
    
    def _extract_company(self, text: str, title: str = "") -> str:
        """Extract company name from text content"""
        # Common patterns for company names
        patterns = [
            r'(?:at|@)\s+([A-Z][a-zA-Z0-9\s&]+?)(?:\s*[-|]|\s+is|\s+hiring)',
            r'([A-Z][a-zA-Z0-9\s&]+?)\s+is\s+(?:hiring|looking|seeking)',
            r'About\s+([A-Z][a-zA-Z0-9\s&]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1).strip()
        
        return "Company"


class JobKeywordsExtractor:
    """Extract key requirements and keywords from job descriptions"""
    
    def __init__(self, groq_service):
        self.groq_service = groq_service
    
    def extract_keywords(self, job_description: str) -> Dict[str, Any]:
        """
        Extract job requirements and keywords from description
        
        Args:
            job_description: Full job description text
            
        Returns:
            Dictionary containing extracted requirements
        """
        system_prompt = "You are an expert job description analyzer."
        
        user_prompt = f"""Extract job requirements as JSON. Output ONLY the JSON object, no other text.

Example format:
{{
  "required_skills": ["Python", "AWS"],
  "preferred_skills": ["Kubernetes"],
  "experience_requirements": ["5+ years"],
  "education_requirements": ["Bachelor's in CS"],
  "key_responsibilities": ["Lead team"],
  "keywords": ["microservices", "agile"],
  "experience_years": 5,
  "seniority_level": "senior",
  "job_title": "Software Engineer",
  "company_name": "Tech Company"
}}

Extract numeric years (e.g., "5+ years" -> 5) and infer seniority level.
If something is not mentioned, use null or empty array.

Job description:
{job_description}"""

        try:
            response = self.groq_service.chat_completion(
                messages=[{"role": "user", "content": user_prompt}],
                system_prompt=system_prompt,
                temperature=0.1,
                max_tokens=1500
            )
            
            # Clean up response
            response = response.strip()
            if response.startswith('```'):
                response = response.split('```')[1]
                if response.startswith('json'):
                    response = response[4:]
            response = response.strip()
            
            import json
            return json.loads(response)
            
        except Exception as e:
            return {
                'error': str(e),
                'required_skills': [],
                'preferred_skills': [],
                'experience_requirements': [],
                'education_requirements': [],
                'key_responsibilities': [],
                'keywords': [],
                'experience_years': None,
                'seniority_level': None
            }
