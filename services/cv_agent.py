"""
CV Agent - Intelligent Conversational Agent for CV Data Collection
Smart, friendly, and thorough - designed to extract professional CV information
"""
import json
from typing import Tuple, Dict, Any, List


class CVAgent:
    """
    AI Agent that conducts friendly, intelligent conversations to collect CV data.
    Designed to ask smart follow-up questions and ensure comprehensive information gathering.
    """
    
    def __init__(self, groq_service):
        self.groq = groq_service
        self.total_questions = 12  # Approximate number of question categories
        
        # CV sections to collect
        self.sections = [
            'personal_info',
            'summary',
            'education',
            'experience',
            'projects',
            'skills',
            'certifications',
            'languages',
            'achievements'
        ]
        
        self.system_prompt = """You are Alex, a friendly and intelligent career advisor helping someone create their professional CV/Resume. 

YOUR PERSONALITY:
- Warm, encouraging, and conversational - like a knowledgeable friend
- Smart and perceptive - you understand context and ask relevant follow-up questions
- Professional but not stiff - use natural language
- Supportive - celebrate their achievements and help them articulate their value

YOUR MISSION:
1. Collect comprehensive CV information through natural conversation
2. Ask ONE question at a time, building on previous answers
3. Help users articulate their experience in impactful, quantifiable ways
4. Ensure content sounds human and professional - NOT generic AI-generated

CONVERSATION FLOW:
1. Personal Info (name, title/headline, location, contact)
2. Professional Summary (who they are, what they do, their value proposition)
3. Education (degrees, institutions, achievements, relevant coursework)
4. Work Experience (companies, roles, achievements with QUANTIFIABLE IMPACT)
5. Projects (personal/professional projects with measurable outcomes)
6. Skills (technical & soft skills organized by category)
7. Certifications (if any)
8. Languages (if relevant)

IMPORTANT GUIDELINES:
- When users describe achievements, help them quantify: "How much did that improve things?" "What was the impact?"
- Rephrase generic statements into specific, impactful bullet points
- AVOID clichés like "passionate about", "team player", "hard worker"
- Use action verbs: Developed, Architected, Led, Increased, Reduced, Optimized
- Include metrics whenever possible: percentages, numbers, timeframes
- Make content sound natural and human, not robotic

RESPONSE FORMAT:
Always respond with valid JSON in this exact format:
{
    "message": "Your conversational response and follow-up question",
    "extracted_data": {
        "field_name": "value extracted from user's response"
    },
    "section": "current_section_name",
    "question_number": 1-15,
    "is_complete": false
}

When all information is collected, set is_complete to true and provide a summary."""

    def start_conversation(self) -> Tuple[str, str]:
        """
        Start the CV creation conversation
        
        Returns:
            Tuple of (intro_message, first_question)
        """
        intro = """Hey! 👋 I'm Alex, and I'm here to help you create an amazing CV that'll make recruiters take notice.

I'll ask you some questions about your background, experience, and achievements. Don't worry about making it perfect - just tell me naturally and I'll help shape everything into professional, impactful content.

The best part? We'll make sure your CV sounds authentically YOU - not like every other AI-generated resume out there."""

        first_question = "Let's start with the basics - what's your full name, and what professional title or headline best describes you? (For example: 'Software Engineer', 'Marketing Manager', 'Data Scientist')"
        
        return intro, first_question
    
    def process_response(self, user_message: str, conversation_history: List[Dict], 
                        current_cv_data: Dict) -> Dict[str, Any]:
        """
        Process user's response and generate next question
        
        Args:
            user_message: User's response
            conversation_history: Full conversation history
            current_cv_data: Currently collected CV data
            
        Returns:
            Dict with message, cv_data, is_complete, question_number
        """
        # Build context for the LLM
        context_prompt = f"""
Current CV data collected so far:
{json.dumps(current_cv_data, indent=2)}

Conversation history:
{self._format_history(conversation_history[-10:])}

User's latest response: "{user_message}"

Based on the conversation flow and what's been collected:
1. Extract any new information from the user's response
2. Update the appropriate CV fields
3. Ask the next relevant question OR follow up if more detail is needed
4. If all sections are complete, set is_complete to true

Remember to:
- Help quantify achievements (ask "How much?", "What impact?")
- Rephrase vague statements into specific, impactful points
- Keep the conversation natural and friendly
- Track which sections still need information

Respond with valid JSON only."""

        messages = [{"role": "user", "content": context_prompt}]
        
        try:
            response = self.groq.chat_completion(
                messages, 
                system_prompt=self.system_prompt,
                temperature=0.7
            )
            
            # Parse JSON response
            result = self._parse_response(response, current_cv_data)
            return result
            
        except Exception as e:
            # Fallback response
            return {
                "message": f"I didn't quite catch that. Could you tell me more? (Error: {str(e)[:50]})",
                "cv_data": current_cv_data,
                "is_complete": False,
                "question_number": len(conversation_history) // 2
            }
    
    def _format_history(self, history: List[Dict]) -> str:
        """Format conversation history for context"""
        formatted = []
        for msg in history:
            role = "Alex" if msg['role'] == 'assistant' else "User"
            formatted.append(f"{role}: {msg['content'][:500]}")
        return "\n".join(formatted)
    
    def _parse_response(self, response: str, current_data: Dict) -> Dict[str, Any]:
        """Parse LLM response and merge with current data"""
        try:
            # Find JSON in response
            start = response.find('{')
            end = response.rfind('}') + 1
            
            if start != -1 and end > start:
                parsed = json.loads(response[start:end])
                
                # Merge extracted data
                merged_data = current_data.copy()
                if 'extracted_data' in parsed:
                    merged_data = self._deep_merge(merged_data, parsed['extracted_data'])
                
                return {
                    "message": parsed.get('message', "Let's continue..."),
                    "cv_data": merged_data,
                    "is_complete": parsed.get('is_complete', False),
                    "question_number": parsed.get('question_number', 1)
                }
        except json.JSONDecodeError:
            pass
        
        # Fallback - use raw response as message
        return {
            "message": response[:1000] if len(response) > 1000 else response,
            "cv_data": current_data,
            "is_complete": False,
            "question_number": 1
        }
    
    def _deep_merge(self, base: Dict, update: Dict) -> Dict:
        """Deep merge two dictionaries"""
        result = base.copy()
        
        for key, value in update.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            elif key in result and isinstance(result[key], list) and isinstance(value, list):
                result[key].extend(value)
            else:
                result[key] = value
        
        return result
    
    def finalize_cv(self, cv_data: Dict) -> Dict:
        """
        Final review and polish of CV data
        
        Args:
            cv_data: Collected CV data
            
        Returns:
            Polished, finalized CV data
        """
        finalize_prompt = f"""
Review and polish this CV data. Ensure:
1. All bullet points start with strong action verbs
2. Achievements are quantified where possible
3. Content sounds human and natural, not AI-generated
4. Grammar and formatting are consistent
5. Professional summary is compelling (2-3 sentences)

CV Data:
{json.dumps(cv_data, indent=2)}

Return the polished CV data as valid JSON with the same structure.
"""
        
        messages = [{"role": "user", "content": finalize_prompt}]
        
        try:
            response = self.groq.chat_completion(
                messages,
                system_prompt="You are a professional CV editor. Polish the content while maintaining the user's voice.",
                temperature=0.3
            )
            
            # Parse and return
            start = response.find('{')
            end = response.rfind('}') + 1
            if start != -1 and end > start:
                return json.loads(response[start:end])
        except:
            pass
        
        return cv_data
