import openai
import json
import os
from typing import List, Dict, Any, Optional
from datetime import datetime
from src.models.database import db, CompanyEmployee, DefinedEmployee, EmployeeMemory, Message, Conversation, UsageStats

class AIService:
    """Service for handling AI interactions with multiple providers"""
    
    def __init__(self):
        self.openai_client = openai.OpenAI(
            api_key=os.getenv('OPENAI_API_KEY'),
            base_url=os.getenv('OPENAI_API_BASE', 'https://api.openai.com/v1')
        )
        
    def get_employee_prompt(self, company_employee: CompanyEmployee) -> str:
        """Build the complete prompt for an employee"""
        base_prompt = company_employee.defined_employee.base_prompt
        
        # Add custom prompt layer if exists
        if company_employee.custom_prompt_layer:
            base_prompt += f"\n\n{company_employee.custom_prompt_layer}"
        
        # Add specialization constraints
        specialization = company_employee.defined_employee.specialization
        constraint_prompt = f"""

IMPORTANT CONSTRAINTS:
- You are specialized in {specialization} only
- Do not provide advice or assistance outside of {specialization}
- If asked about topics outside your specialization, politely redirect the user to seek appropriate expertise
- Always stay within your role and expertise boundaries
- If unsure whether a request is within your specialization, err on the side of caution and decline

Your responses should be professional, helpful, and focused on {specialization} matters only."""
        
        base_prompt += constraint_prompt
        
        return base_prompt
    
    def get_employee_memory_context(self, company_employee_id: str, current_message: str, 
                                   conversation_history: List[Dict], limit: int = 5) -> str:
        """Get relevant memory context using advanced semantic search"""
        try:
            from src.services.memory_service import memory_service
            
            # Get contextually relevant memories
            memories = memory_service.get_contextual_memories(
                company_employee_id, current_message, conversation_history, limit
            )
            
            if not memories:
                return ""
            
            memory_context = "\n\nRELEVANT CONTEXT FROM PREVIOUS INTERACTIONS:\n"
            for memory in memories:
                memory_context += f"- {memory['key']}: {memory['content']}\n"
                if memory.get('context_hint'):
                    memory_context += f"  (Context: {memory['context_hint']})\n"
            
            return memory_context
            
        except Exception as e:
            print(f"Error getting memory context: {str(e)}")
            # Fallback to simple memory retrieval
            memories = EmployeeMemory.query.filter_by(
                company_employee_id=company_employee_id
            ).order_by(EmployeeMemory.updated_at.desc()).limit(limit).all()
            
            if not memories:
                return ""
            
            memory_context = "\n\nRELEVANT CONTEXT FROM PREVIOUS INTERACTIONS:\n"
            for memory in memories:
                memory_context += f"- {memory.memory_key}: {memory.memory_value}\n"
            
            return memory_context
    
    def extract_and_store_memory(self, company_employee_id: str, conversation_id: str, 
                                user_message: str, ai_response: str, conversation_history: List[Dict] = None):
        """Extract and store important information using advanced memory service"""
        try:
            from src.services.memory_service import memory_service
            
            # Extract semantic memories using the advanced service
            memories = memory_service.extract_semantic_memories(
                company_employee_id, conversation_id, user_message, ai_response, 
                conversation_history or []
            )
            
            # Store each extracted memory
            for memory_data in memories:
                memory_service.store_memory(company_employee_id, memory_data, conversation_id)
            
        except Exception as e:
            print(f"Error extracting memory: {str(e)}")
            # Don't fail the main conversation if memory extraction fails
            pass
    
    def check_specialization_compliance(self, company_employee: CompanyEmployee, 
                                      user_message: str) -> tuple[bool, str]:
        """Check if the user's request is within the employee's specialization"""
        specialization = company_employee.defined_employee.specialization
        
        compliance_prompt = f"""
You are a specialization compliance checker. Your job is to determine if a user's request is within the scope of a specific specialization.

Specialization: {specialization}
User request: {user_message}

Analyze if this request is within the scope of {specialization}. Consider:
1. Is the request directly related to {specialization}?
2. Would a professional in {specialization} typically handle this request?
3. Does the request require expertise outside of {specialization}?

Respond with a JSON object:
{{
    "compliant": true/false,
    "reason": "brief explanation of why it is or isn't compliant",
    "suggested_response": "if not compliant, suggest a polite response to redirect the user"
}}
"""
        
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": compliance_prompt}],
                temperature=0.1
            )
            
            result = json.loads(response.choices[0].message.content)
            
            if result['compliant']:
                return True, ""
            else:
                return False, result.get('suggested_response', 
                    f"I'm sorry, but that request is outside my specialization in {specialization}. "
                    f"Please consult with an appropriate expert for that matter.")
                
        except Exception as e:
            print(f"Error checking compliance: {str(e)}")
            # If compliance check fails, allow the request to proceed
            return True, ""
    
    def generate_response(self, company_employee_id: str, conversation_id: str, 
                         user_message: str, conversation_history: List[Dict]) -> Dict[str, Any]:
        """Generate AI response for a company employee"""
        try:
            # Get company employee and defined employee
            company_employee = CompanyEmployee.query.get(company_employee_id)
            if not company_employee:
                raise ValueError("Company employee not found")
            
            # Check specialization compliance
            is_compliant, redirect_message = self.check_specialization_compliance(
                company_employee, user_message
            )
            
            if not is_compliant:
                return {
                    'response': redirect_message,
                    'tokens_used': 0,
                    'model_used': 'compliance_check',
                    'cost_usd': 0.0,
                    'compliant': False
                }
            
            # Build system prompt
            system_prompt = self.get_employee_prompt(company_employee)
            
            # Add memory context
            memory_context = self.get_employee_memory_context(
                company_employee_id, user_message, conversation_history
            )
            if memory_context:
                system_prompt += memory_context
            
            # Prepare messages for API call
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add conversation history (limit to last 10 messages to manage token usage)
            recent_history = conversation_history[-10:] if len(conversation_history) > 10 else conversation_history
            messages.extend(recent_history)
            
            # Add current user message
            messages.append({"role": "user", "content": user_message})
            
            # Determine model and engine
            llm_engine = company_employee.llm_engine or company_employee.defined_employee.llm_engine
            model_name = company_employee.model_name or company_employee.defined_employee.model_name
            
            # Generate response based on engine
            if llm_engine == 'openai':
                response = self._generate_openai_response(messages, model_name)
            else:
                # For now, fallback to OpenAI. Add other providers later
                response = self._generate_openai_response(messages, model_name)
            
            # Extract and store memory
            self.extract_and_store_memory(
                company_employee_id, conversation_id, user_message, response['response'], conversation_history
            )
            
            # Update usage statistics
            self._update_usage_stats(
                company_employee.company_id, 
                company_employee_id, 
                response['tokens_used'], 
                response['cost_usd']
            )
            
            response['compliant'] = True
            return response
            
        except Exception as e:
            print(f"Error generating response: {str(e)}")
            return {
                'response': "I apologize, but I'm experiencing technical difficulties. Please try again later.",
                'tokens_used': 0,
                'model_used': 'error',
                'cost_usd': 0.0,
                'error': str(e),
                'compliant': True
            }
    
    def _generate_openai_response(self, messages: List[Dict], model_name: str) -> Dict[str, Any]:
        """Generate response using OpenAI API"""
        try:
            response = self.openai_client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=0.7,
                max_tokens=1000
            )
            
            # Calculate cost (approximate)
            tokens_used = response.usage.total_tokens
            cost_per_token = self._get_openai_cost_per_token(model_name)
            cost_usd = tokens_used * cost_per_token
            
            return {
                'response': response.choices[0].message.content,
                'tokens_used': tokens_used,
                'model_used': model_name,
                'cost_usd': cost_usd
            }
            
        except Exception as e:
            raise Exception(f"OpenAI API error: {str(e)}")
    
    def _get_openai_cost_per_token(self, model_name: str) -> float:
        """Get approximate cost per token for OpenAI models"""
        # These are approximate costs - update with actual pricing
        cost_map = {
            'gpt-4o': 0.00003,  # $30 per 1M tokens (average input/output)
            'gpt-4o-mini': 0.000001,  # $1 per 1M tokens (average input/output)
            'gpt-4': 0.00006,  # $60 per 1M tokens (average input/output)
            'gpt-3.5-turbo': 0.000002,  # $2 per 1M tokens (average input/output)
        }
        return cost_map.get(model_name, 0.00003)  # Default to gpt-4o pricing
    
    def _update_usage_stats(self, company_id: str, company_employee_id: str, 
                           tokens_used: int, cost_usd: float):
        """Update daily usage statistics"""
        try:
            from datetime import date
            today = date.today()
            
            # Get or create usage stats for today
            usage_stat = UsageStats.query.filter_by(
                company_id=company_id,
                company_employee_id=company_employee_id,
                date=today
            ).first()
            
            if usage_stat:
                usage_stat.messages_count += 1
                usage_stat.tokens_used += tokens_used
                usage_stat.cost_usd += cost_usd
            else:
                usage_stat = UsageStats(
                    company_id=company_id,
                    company_employee_id=company_employee_id,
                    date=today,
                    messages_count=1,
                    tokens_used=tokens_used,
                    cost_usd=cost_usd
                )
                db.session.add(usage_stat)
            
            db.session.commit()
            
        except Exception as e:
            print(f"Error updating usage stats: {str(e)}")
            # Don't fail the main operation if stats update fails
            pass

# Global AI service instance
ai_service = AIService()

