"""
Premium+ Services - CV Optimizer Service
Optimizes resumes based on job descriptions
"""
import json
from typing import Dict, Any, Optional


class CVOptimizerService:
    """Service for optimizing CVs based on job descriptions"""
    
    def __init__(self, groq_service):
        self.groq_service = groq_service
    
    def optimize_resume(
        self,
        resume_data: Dict[str, Any],
        job_description: str,
        job_keywords: Dict[str, Any],
        output_language: str = "english"
    ) -> Dict[str, Any]:
        """
        Optimize resume for a specific job description
        
        Args:
            resume_data: Original resume data (JSON)
            job_description: Job description text
            job_keywords: Extracted job keywords and requirements
            output_language: Language for output (default: english)
            
        Returns:
            Optimized resume data
        """
        system_prompt = "You are an expert resume editor. Output only valid JSON."
        
        # Build the schema based on input structure
        schema = {
            "personal_info": {
                "name": "string",
                "title": "string - optimize for the job",
                "email": "string",
                "phone": "string",
                "location": "string",
                "linkedin": "string",
                "github": "string",
                "website": "string"
            },
            "summary": "string - tailored professional summary",
            "education": [
                {
                    "id": "string",
                    "institution": "string",
                    "degree": "string",
                    "area": "string",
                    "location": "string",
                    "start_date": "string",
                    "end_date": "string",
                    "gpa": "string",
                    "highlights": ["string"]
                }
            ],
            "experiences": [
                {
                    "id": "string",
                    "company": "string",
                    "position": "string",
                    "location": "string",
                    "start_date": "string",
                    "end_date": "string",
                    "highlights": ["string - action verbs, quantified achievements"]
                }
            ],
            "projects": [
                {
                    "id": "string",
                    "name": "string",
                    "description": "string",
                    "url": "string",
                    "start_date": "string",
                    "end_date": "string",
                    "highlights": ["string"]
                }
            ],
            "skills": {
                "technical": ["string"],
                "soft": ["string"],
                "languages": ["string"]
            }
        }
        
        user_prompt = f"""Tailor this resume for the job. Output ONLY the JSON object, no other text.

IMPORTANT: Generate ALL text content (summary, descriptions, skills) in {output_language}.

Rules:
- Rephrase content to highlight relevant experience
- DO NOT invent new information
- Use action verbs and quantifiable achievements
- Keep proper nouns (names, company names, locations) unchanged
- Translate job titles, descriptions, and skills to {output_language}
- Preserve the structure of any customSections from the original resume
- Improve custom section content the same way as standard sections
- Preserve original date ranges exactly - do not modify years
- Calculate and emphasize total relevant experience duration when it matches requirements
- Do NOT use em dash anywhere in the writing/output, even if it exists, remove it
- Reorder skills to prioritize those mentioned in job requirements
- Add relevant keywords from job description naturally into experience highlights

Job Description:
{job_description}

Keywords to emphasize:
{json.dumps(job_keywords, indent=2)}

Original Resume:
{json.dumps(resume_data, indent=2)}

Output in this JSON format:
{json.dumps(schema, indent=2)}"""

        try:
            response = self.groq_service.chat_completion(
                messages=[{"role": "user", "content": user_prompt}],
                system_prompt=system_prompt,
                temperature=0.3,
                max_tokens=6000
            )
            
            # Clean up response
            response = response.strip()
            if response.startswith('```'):
                response = response.split('```')[1]
                if response.startswith('json'):
                    response = response[4:]
            response = response.strip()
            
            optimized_data = json.loads(response)
            
            return {
                'success': True,
                'data': optimized_data
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to optimize resume: {str(e)}'
            }
    
    def calculate_match_score(
        self,
        resume_data: Dict[str, Any],
        job_keywords: Dict[str, Any]
    ) -> int:
        """
        Calculate how well the resume matches the job requirements
        
        Args:
            resume_data: Resume data
            job_keywords: Extracted job keywords
            
        Returns:
            Match score (0-100)
        """
        score = 0
        max_score = 100
        
        # Extract all text from resume for matching
        resume_text = json.dumps(resume_data).lower()
        
        # Check required skills (40 points)
        required_skills = job_keywords.get('required_skills', [])
        if required_skills:
            matched = sum(1 for skill in required_skills if skill.lower() in resume_text)
            score += int((matched / len(required_skills)) * 40)
        else:
            score += 20  # Partial score if no required skills specified
        
        # Check preferred skills (20 points)
        preferred_skills = job_keywords.get('preferred_skills', [])
        if preferred_skills:
            matched = sum(1 for skill in preferred_skills if skill.lower() in resume_text)
            score += int((matched / len(preferred_skills)) * 20)
        else:
            score += 10
        
        # Check keywords (20 points)
        keywords = job_keywords.get('keywords', [])
        if keywords:
            matched = sum(1 for kw in keywords if kw.lower() in resume_text)
            score += int((matched / len(keywords)) * 20)
        else:
            score += 10
        
        # Check experience years (10 points)
        required_years = job_keywords.get('experience_years')
        if required_years:
            experiences = resume_data.get('experiences', [])
            if experiences:
                # Rough estimation - each experience is ~2 years
                estimated_years = len(experiences) * 2
                if estimated_years >= required_years:
                    score += 10
                else:
                    score += int((estimated_years / required_years) * 10)
        else:
            score += 5
        
        # Check education (10 points)
        education_reqs = job_keywords.get('education_requirements', [])
        if education_reqs:
            education = resume_data.get('education', [])
            if education:
                score += 10
        else:
            score += 5
        
        return min(score, max_score)
    
    def get_improvement_suggestions(
        self,
        original_data: Dict[str, Any],
        optimized_data: Dict[str, Any],
        job_keywords: Dict[str, Any]
    ) -> list:
        """
        Generate list of improvements made during optimization
        
        Returns:
            List of improvement descriptions
        """
        improvements = []
        
        # Check if summary was improved
        if original_data.get('summary') != optimized_data.get('summary'):
            improvements.append("Professional summary tailored to job requirements")
        
        # Check skills changes
        orig_tech = set(original_data.get('skills', {}).get('technical', []))
        opt_tech = set(optimized_data.get('skills', {}).get('technical', []))
        if orig_tech != opt_tech:
            new_skills = opt_tech - orig_tech
            if new_skills:
                improvements.append(f"Added relevant skills: {', '.join(list(new_skills)[:3])}")
            improvements.append("Skills reordered to prioritize job-relevant ones")
        
        # Check experience improvements
        orig_exp = original_data.get('experiences', [])
        opt_exp = optimized_data.get('experiences', [])
        if orig_exp and opt_exp:
            improvements.append("Experience highlights optimized with action verbs")
            improvements.append("Achievements aligned with job requirements")
        
        # Add keyword-based improvements
        keywords = job_keywords.get('keywords', [])
        if keywords:
            improvements.append(f"Integrated key terms: {', '.join(keywords[:5])}")
        
        return improvements
