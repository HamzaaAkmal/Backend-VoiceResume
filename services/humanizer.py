"""
Content Humanizer - Make AI-generated content sound natural and human
Avoids common AI writing patterns that trigger "AI-generated" detection
"""
import json
import random
from typing import Dict, Any, List


class ContentHumanizer:
    """
    Transforms CV content to sound natural, human-written, and avoid
    common AI writing patterns that HR might flag as AI-generated.
    """
    
    def __init__(self, groq_service):
        self.groq = groq_service
        
        # Common AI patterns to avoid
        self.ai_patterns = [
            "passionate about",
            "dedicated to",
            "committed to excellence",
            "results-driven",
            "team player",
            "excellent communication skills",
            "fast-paced environment",
            "leverage my skills",
            "proven track record",
            "seeking to utilize",
            "highly motivated",
            "detail-oriented",
            "dynamic individual",
            "synergy",
            "paradigm shift",
            "think outside the box",
            "go-getter",
            "self-starter",
            "hit the ground running",
            "wear many hats",
        ]
        
        # Strong action verbs for achievements
        self.action_verbs = [
            "Developed", "Built", "Designed", "Implemented", "Created",
            "Engineered", "Architected", "Launched", "Delivered", "Led",
            "Managed", "Coordinated", "Spearheaded", "Pioneered", "Established",
            "Reduced", "Increased", "Improved", "Optimized", "Streamlined",
            "Automated", "Integrated", "Deployed", "Scaled", "Transformed",
            "Analyzed", "Researched", "Identified", "Resolved", "Troubleshot"
        ]
        
        self.humanizer_prompt = """You are an expert CV writer who makes content sound authentically human.

YOUR TASK:
Transform the given CV content to sound natural and human-written while maintaining professionalism.

RULES:
1. AVOID these AI clichés: "passionate about", "dedicated to", "committed to", "results-driven", 
   "team player", "excellent communication", "fast-paced environment", "proven track record",
   "highly motivated", "detail-oriented", "synergy", "leverage"

2. USE specific, concrete language:
   - BAD: "Improved team efficiency"  
   - GOOD: "Cut sprint delivery time from 3 weeks to 2 weeks by implementing daily standups"

3. QUANTIFY achievements:
   - BAD: "Increased sales significantly"
   - GOOD: "Grew quarterly revenue by 34% ($2.1M) through targeted B2B outreach"

4. START bullets with strong action verbs: Built, Designed, Led, Reduced, Automated, etc.

5. VARY sentence structure and length - don't make everything sound formulaic

6. ADD specific details that only a human would know:
   - Technologies used
   - Team sizes
   - Specific challenges overcome
   - Actual metrics and numbers

7. KEEP the person's voice - if they used casual language, keep some of that personality

8. MAKE IT REAL - use language that sounds like how a professional talks, not how an AI writes

Return the humanized content in the same JSON structure as the input."""

    def humanize_cv_content(self, cv_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Humanize all text content in CV data
        
        Args:
            cv_data: CV data dictionary
            
        Returns:
            Humanized CV data
        """
        # Create a copy to avoid modifying original
        humanized = cv_data.copy()
        
        # Skip humanizing summary - keep user's original summary
        # Users write their own summaries in form mode
        
        # Humanize experience highlights
        if humanized.get('experience'):
            humanized['experience'] = self._humanize_experience(humanized['experience'])
        
        if humanized.get('work_experience'):
            humanized['work_experience'] = self._humanize_experience(humanized['work_experience'])
        
        # Humanize projects
        if humanized.get('projects'):
            humanized['projects'] = self._humanize_projects(humanized['projects'])
        
        # Humanize achievements
        if humanized.get('achievements'):
            humanized['achievements'] = self._humanize_achievements(humanized['achievements'])
        
        return humanized
    
    def humanize_text(self, text: str) -> str:
        """
        Humanize a single text string
        
        Args:
            text: Text to humanize
            
        Returns:
            Humanized text
        """
        return self._humanize_text(text, 'general')
    
    def _humanize_text(self, text: Any, context: str) -> Any:
        """Internal method to humanize text with context"""
        if not text:
            return text
        
        if isinstance(text, list):
            return [self._humanize_text(item, context) for item in text]
        
        if not isinstance(text, str):
            return text
        
        # Quick check - if text doesn't contain AI patterns, return as-is
        if not any(pattern.lower() in text.lower() for pattern in self.ai_patterns):
            return text
        
        # Use LLM to humanize
        prompt = f"""
Humanize this {context} text. Make it sound natural and specific, not generic AI-written:

Original: "{text}"

Remember:
- Remove clichés
- Add specificity  
- Keep it professional but human
- Maintain the same length approximately

Return ONLY the humanized text, nothing else."""

        try:
            response = self.groq.chat_completion(
                [{"role": "user", "content": prompt}],
                system_prompt=self.humanizer_prompt,
                temperature=0.6
            )
            return response.strip().strip('"')
        except:
            # Fallback: basic pattern replacement
            return self._basic_humanize(text)
    
    def _humanize_experience(self, experience: Any) -> Any:
        """Humanize experience entries"""
        if not experience:
            return experience
        
        if isinstance(experience, str):
            return self._humanize_text(experience, 'experience')
        
        if isinstance(experience, dict):
            experience = [experience]
        
        humanized = []
        for exp in experience:
            if isinstance(exp, str):
                humanized.append(self._humanize_text(exp, 'experience'))
                continue
            
            if isinstance(exp, dict):
                exp_copy = exp.copy()
                
                # Humanize highlights/responsibilities
                for key in ['highlights', 'responsibilities', 'achievements', 'bullets']:
                    if exp_copy.get(key):
                        exp_copy[key] = self._humanize_bullets(exp_copy[key])
                
                humanized.append(exp_copy)
        
        return humanized
    
    def _humanize_projects(self, projects: Any) -> Any:
        """Humanize project entries"""
        if not projects:
            return projects
        
        if isinstance(projects, str):
            return self._humanize_text(projects, 'project')
        
        if isinstance(projects, dict):
            projects = [projects]
        
        humanized = []
        for proj in projects:
            if isinstance(proj, str):
                humanized.append(self._humanize_text(proj, 'project'))
                continue
            
            if isinstance(proj, dict):
                proj_copy = proj.copy()
                
                if proj_copy.get('summary') or proj_copy.get('description'):
                    key = 'summary' if 'summary' in proj_copy else 'description'
                    proj_copy[key] = self._humanize_text(proj_copy[key], 'project summary')
                
                if proj_copy.get('highlights'):
                    proj_copy['highlights'] = self._humanize_bullets(proj_copy['highlights'])
                
                humanized.append(proj_copy)
        
        return humanized
    
    def _humanize_achievements(self, achievements: Any) -> Any:
        """Humanize achievements"""
        if not achievements:
            return achievements
        
        if isinstance(achievements, str):
            return self._humanize_text(achievements, 'achievement')
        
        return [self._humanize_text(ach, 'achievement') for ach in achievements]
    
    def _humanize_bullets(self, bullets: Any) -> List[str]:
        """Humanize bullet points"""
        if not bullets:
            return bullets
        
        if isinstance(bullets, str):
            bullets = [bullets]
        
        humanized = []
        for bullet in bullets:
            if isinstance(bullet, str):
                # Ensure starts with action verb
                humanized_bullet = self._ensure_action_verb(bullet)
                # Check for AI patterns
                humanized_bullet = self._humanize_text(humanized_bullet, 'achievement bullet')
                humanized.append(humanized_bullet)
            else:
                humanized.append(bullet)
        
        return humanized
    
    def _ensure_action_verb(self, text: str) -> str:
        """Ensure text starts with a strong action verb"""
        if not text:
            return text
        
        text = text.strip()
        first_word = text.split()[0] if text else ""
        
        # Check if already starts with action verb
        if first_word in self.action_verbs:
            return text
        
        # Check if starts with weak patterns
        weak_starts = [
            "responsible for",
            "helped with",
            "assisted in",
            "worked on",
            "involved in",
            "participated in",
            "was part of"
        ]
        
        text_lower = text.lower()
        for weak in weak_starts:
            if text_lower.startswith(weak):
                # Try to find a better action verb based on content
                if 'develop' in text_lower or 'build' in text_lower or 'creat' in text_lower:
                    return "Developed " + text[len(weak):].strip()
                if 'manage' in text_lower or 'lead' in text_lower:
                    return "Led " + text[len(weak):].strip()
                if 'improv' in text_lower or 'optimiz' in text_lower:
                    return "Improved " + text[len(weak):].strip()
                # Default
                return "Contributed to " + text[len(weak):].strip()
        
        return text
    
    def _basic_humanize(self, text: str) -> str:
        """Basic pattern replacement without LLM"""
        replacements = {
            "passionate about": "focused on",
            "dedicated to": "experienced in",
            "committed to excellence": "consistent delivery",
            "results-driven": "",
            "team player": "collaborative",
            "excellent communication skills": "clear technical communication",
            "fast-paced environment": "dynamic teams",
            "proven track record": "demonstrated success",
            "highly motivated": "self-directed",
            "detail-oriented": "thorough",
            "leverage my skills": "apply expertise",
        }
        
        result = text
        for pattern, replacement in replacements.items():
            result = result.replace(pattern, replacement)
            result = result.replace(pattern.capitalize(), replacement.capitalize())
        
        # Clean up double spaces
        while "  " in result:
            result = result.replace("  ", " ")
        
        return result.strip()
    
    def analyze_ai_score(self, text: str) -> Dict[str, Any]:
        """
        Analyze text for AI-generated patterns
        
        Args:
            text: Text to analyze
            
        Returns:
            Dict with score and detected patterns
        """
        detected = []
        
        text_lower = text.lower()
        for pattern in self.ai_patterns:
            if pattern.lower() in text_lower:
                detected.append(pattern)
        
        # Score from 0-100 (lower is more human)
        score = min(100, len(detected) * 15)
        
        return {
            'ai_score': score,
            'detected_patterns': detected,
            'is_likely_ai': score > 40,
            'recommendation': 'Consider humanizing' if score > 30 else 'Looks natural'
        }
