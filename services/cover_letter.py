"""
Premium+ Services - Cover Letter Generator
Generates professional cover letters based on resume and job description
"""
import json
from typing import Dict, Any, Optional


class CoverLetterService:
    """Service for generating cover letters"""
    
    def __init__(self, groq_service):
        self.groq_service = groq_service
    
    def generate_cover_letter(
        self,
        resume_data: Dict[str, Any],
        job_description: str,
        output_language: str = "english"
    ) -> Dict[str, Any]:
        """
        Generate a cover letter for a job application
        
        Args:
            resume_data: Resume data (JSON)
            job_description: Job description text
            output_language: Language for output
            
        Returns:
            Generated cover letter
        """
        system_prompt = "You are a professional career coach and resume writer. Write compelling, personalized cover letters."
        
        user_prompt = f"""Write a brief cover letter for this job application.

IMPORTANT: Write in {output_language}.

Job Description:
{job_description}

Candidate Resume (JSON):
{json.dumps(resume_data, indent=2)}

Requirements:
- 100-150 words maximum
- 3-4 short paragraphs
- Opening: Reference ONE specific thing from the job description (product, tech stack, or problem they're solving) - not generic excitement about "the role"
- Middle: Pick 1-2 qualifications from resume that DIRECTLY match stated requirements - prioritize relevance over impressiveness
- Closing: Simple availability to discuss, no desperate enthusiasm
- If resume shows career transition, frame the pivot as intentional and relevant
- Extract company name from job description - do not use placeholders
- DO NOT invent information not in the resume
- Tone: Confident peer, not eager applicant
- Do NOT use em dash anywhere in the writing/output, even if it exists, remove it
- Do not start with "Dear Hiring Manager" - use the company name if known

Output plain text only. No JSON, no markdown formatting."""

        try:
            response = self.groq_service.chat_completion(
                messages=[{"role": "user", "content": user_prompt}],
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=500
            )
            
            # Clean up response
            content = response.strip()
            
            # Count words
            word_count = len(content.split())
            
            return {
                'success': True,
                'content': content,
                'word_count': word_count,
                'language': output_language
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to generate cover letter: {str(e)}'
            }
    
    def generate_cover_letter_pdf(
        self,
        content: str,
        candidate_name: str,
        output_path: str
    ) -> Dict[str, Any]:
        """
        Generate PDF from cover letter content
        
        Args:
            content: Cover letter text
            candidate_name: Name for the PDF
            output_path: Where to save the PDF
            
        Returns:
            Dictionary with PDF path
        """
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.lib.units import inch
            from reportlab.lib.enums import TA_LEFT
            
            # Create PDF
            doc = SimpleDocTemplate(
                output_path,
                pagesize=letter,
                rightMargin=inch,
                leftMargin=inch,
                topMargin=inch,
                bottomMargin=inch
            )
            
            # Styles
            styles = getSampleStyleSheet()
            body_style = ParagraphStyle(
                'Body',
                parent=styles['Normal'],
                fontSize=11,
                leading=16,
                alignment=TA_LEFT,
                spaceAfter=12
            )
            
            # Build content
            story = []
            
            # Split into paragraphs
            paragraphs = content.strip().split('\n\n')
            
            for para in paragraphs:
                if para.strip():
                    p = Paragraph(para.strip().replace('\n', '<br/>'), body_style)
                    story.append(p)
                    story.append(Spacer(1, 0.2 * inch))
            
            # Build PDF
            doc.build(story)
            
            import os
            file_size = os.path.getsize(output_path) if os.path.exists(output_path) else 0
            
            return {
                'success': True,
                'pdf_path': output_path,
                'file_size': file_size
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to generate PDF: {str(e)}'
            }


class OutreachMessageService:
    """Service for generating LinkedIn/email outreach messages"""
    
    def __init__(self, groq_service):
        self.groq_service = groq_service
    
    def generate_linkedin_message(
        self,
        resume_data: Dict[str, Any],
        job_description: str,
        recipient_name: Optional[str] = None,
        output_language: str = "english"
    ) -> Dict[str, Any]:
        """
        Generate a LinkedIn outreach message
        
        Args:
            resume_data: Resume data
            job_description: Job description
            recipient_name: Optional recipient name
            output_language: Language for output
            
        Returns:
            Generated message
        """
        system_prompt = "You are a professional networking coach. Write genuine, engaging cold outreach messages."
        
        recipient_greeting = f"Hi {recipient_name}," if recipient_name else "Hi,"
        
        user_prompt = f"""Generate a cold outreach message for LinkedIn about this job opportunity.

IMPORTANT: Write in {output_language}.

Job Description:
{job_description}

Candidate Resume (JSON):
{json.dumps(resume_data, indent=2)}

Guidelines:
- 70-100 words maximum (shorter than a cover letter)
- Start with "{recipient_greeting}"
- First sentence: Reference specific detail from job description (team, product, technical challenge) - never open with "I'm reaching out" or "I saw your posting"
- One sentence on strongest matching qualification with a concrete metric if available
- End with low-friction ask: "Worth a quick chat?" not "I'd love the opportunity to discuss"
- Do NOT use em dash anywhere in the writing/output
- Be genuine and human, not salesy

Output plain text only. No JSON, no markdown."""

        try:
            response = self.groq_service.chat_completion(
                messages=[{"role": "user", "content": user_prompt}],
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=300
            )
            
            content = response.strip()
            word_count = len(content.split())
            
            return {
                'success': True,
                'content': content,
                'word_count': word_count,
                'message_type': 'linkedin',
                'language': output_language
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to generate message: {str(e)}'
            }
    
    def generate_cold_email(
        self,
        resume_data: Dict[str, Any],
        job_description: str,
        recipient_name: Optional[str] = None,
        company_name: Optional[str] = None,
        output_language: str = "english"
    ) -> Dict[str, Any]:
        """
        Generate a cold email for job application
        
        Args:
            resume_data: Resume data
            job_description: Job description
            recipient_name: Optional recipient name
            company_name: Optional company name
            output_language: Language for output
            
        Returns:
            Generated email with subject
        """
        system_prompt = "You are a professional career coach. Write effective cold emails that get responses."
        
        candidate_name = resume_data.get('personal_info', {}).get('name', 'Candidate')
        candidate_title = resume_data.get('personal_info', {}).get('title', 'Professional')
        
        user_prompt = f"""Generate a cold email for this job opportunity.

IMPORTANT: Write in {output_language}.

Job Description:
{job_description}

Candidate Resume (JSON):
{json.dumps(resume_data, indent=2)}

Company Name: {company_name or 'the company'}
Recipient Name: {recipient_name or 'Hiring Manager'}

Guidelines:
- Subject line: 10 words max, specific and compelling (no "Application for..." or "Regarding...")
- Email body: 80-120 words
- Opening: Hook with specific company/role detail
- Middle: 1-2 strongest qualifications with metrics
- Closing: Clear, low-pressure call to action
- Sign off with candidate name: {candidate_name}
- Do NOT use em dash anywhere

Output format (plain text):
SUBJECT: [subject line here]

[email body here]"""

        try:
            response = self.groq_service.chat_completion(
                messages=[{"role": "user", "content": user_prompt}],
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=400
            )
            
            content = response.strip()
            
            # Parse subject and body
            subject = ""
            body = content
            
            if content.upper().startswith('SUBJECT:'):
                lines = content.split('\n', 1)
                subject = lines[0].replace('SUBJECT:', '').strip()
                body = lines[1].strip() if len(lines) > 1 else ""
            
            word_count = len(body.split())
            
            return {
                'success': True,
                'subject': subject,
                'content': body,
                'word_count': word_count,
                'message_type': 'cold_email',
                'language': output_language
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to generate email: {str(e)}'
            }
