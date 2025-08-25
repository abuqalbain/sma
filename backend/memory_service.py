import openai
import json
import os
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from src.models.database import db, EmployeeMemory, CompanyEmployee, Conversation, Message
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import pickle
import hashlib

class AdvancedMemoryService:
    """Advanced memory service with semantic search and intelligent retrieval"""
    
    def __init__(self):
        self.openai_client = openai.OpenAI(
            api_key=os.getenv('OPENAI_API_KEY'),
            base_url=os.getenv('OPENAI_API_BASE', 'https://api.openai.com/v1')
        )
        self.vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
        
    def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text using OpenAI's embedding model"""
        try:
            response = self.openai_client.embeddings.create(
                model="text-embedding-ada-002",
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            print(f"Error generating embedding: {str(e)}")
            return []
    
    def extract_semantic_memories(self, company_employee_id: str, conversation_id: str, 
                                 user_message: str, ai_response: str, 
                                 conversation_history: List[Dict]) -> List[Dict]:
        """Extract semantic memories using advanced AI analysis"""
        try:
            # Build context from conversation history
            context = ""
            for msg in conversation_history[-5:]:  # Last 5 messages for context
                context += f"{msg['role']}: {msg['content']}\n"
            
            extraction_prompt = f"""
Analyze the following conversation and extract important semantic memories that should be preserved for future interactions.

Context from previous messages:
{context}

Current exchange:
User: {user_message}
Assistant: {ai_response}

Extract memories in the following categories:
1. FACTS: Concrete information about the user, their business, preferences, or situation
2. PATTERNS: Behavioral patterns, communication style, or recurring themes
3. CONTEXT: Important situational context that affects how to interact with this user
4. PREFERENCES: User preferences for communication style, detail level, or approach
5. GOALS: User's stated or implied goals, objectives, or desired outcomes
6. RELATIONSHIPS: Information about relationships, team members, or organizational structure

For each memory, provide:
- A clear, searchable key phrase (2-5 words)
- Detailed memory content
- Confidence level (0.1-1.0)
- Memory type from the categories above
- Relevance score (0.1-1.0) - how likely this will be useful in future conversations

Return a JSON object with this structure:
{{
    "memories": [
        {{
            "key": "brief_searchable_phrase",
            "content": "detailed_memory_content",
            "type": "FACTS|PATTERNS|CONTEXT|PREFERENCES|GOALS|RELATIONSHIPS",
            "confidence": 0.8,
            "relevance": 0.9,
            "tags": ["tag1", "tag2"],
            "context_hint": "when_to_use_this_memory"
        }}
    ]
}}

Only extract truly valuable memories that would improve future interactions. Quality over quantity.
"""
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": extraction_prompt}],
                temperature=0.1
            )
            
            result = json.loads(response.choices[0].message.content)
            return result.get('memories', [])
            
        except Exception as e:
            print(f"Error extracting semantic memories: {str(e)}")
            return []
    
    def store_memory(self, company_employee_id: str, memory_data: Dict, 
                    conversation_id: str = None) -> bool:
        """Store a memory with semantic indexing"""
        try:
            # Generate embedding for semantic search
            search_text = f"{memory_data['key']} {memory_data['content']}"
            embedding = self.generate_embedding(search_text)
            
            # Create memory hash for deduplication
            memory_hash = hashlib.md5(
                f"{memory_data['key']}:{memory_data['content']}".encode()
            ).hexdigest()
            
            # Check if similar memory already exists
            existing_memory = EmployeeMemory.query.filter_by(
                company_employee_id=company_employee_id,
                memory_hash=memory_hash
            ).first()
            
            if existing_memory:
                # Update existing memory with higher confidence if applicable
                if memory_data.get('confidence', 0) > existing_memory.confidence_score:
                    existing_memory.memory_value = memory_data['content']
                    existing_memory.confidence_score = memory_data.get('confidence', 1.0)
                    existing_memory.relevance_score = memory_data.get('relevance', 1.0)
                    existing_memory.tags = memory_data.get('tags', [])
                    existing_memory.context_hint = memory_data.get('context_hint', '')
                    existing_memory.updated_at = datetime.utcnow()
                    existing_memory.access_count += 1
                return True
            
            # Create new memory
            new_memory = EmployeeMemory(
                company_employee_id=company_employee_id,
                memory_key=memory_data['key'],
                memory_value=memory_data['content'],
                memory_type=memory_data.get('type', 'FACTS'),
                confidence_score=memory_data.get('confidence', 1.0),
                relevance_score=memory_data.get('relevance', 1.0),
                tags=memory_data.get('tags', []),
                context_hint=memory_data.get('context_hint', ''),
                embedding=embedding,
                memory_hash=memory_hash,
                source_conversation_id=conversation_id,
                access_count=0
            )
            
            db.session.add(new_memory)
            db.session.commit()
            return True
            
        except Exception as e:
            print(f"Error storing memory: {str(e)}")
            db.session.rollback()
            return False
    
    def search_memories(self, company_employee_id: str, query: str, 
                       memory_types: List[str] = None, limit: int = 10) -> List[Dict]:
        """Search memories using semantic similarity"""
        try:
            # Generate embedding for the query
            query_embedding = self.generate_embedding(query)
            
            if not query_embedding:
                # Fallback to keyword search
                return self.keyword_search_memories(company_employee_id, query, memory_types, limit)
            
            # Get all memories for the employee
            query_filter = EmployeeMemory.query.filter_by(company_employee_id=company_employee_id)
            
            if memory_types:
                query_filter = query_filter.filter(EmployeeMemory.memory_type.in_(memory_types))
            
            memories = query_filter.all()
            
            if not memories:
                return []
            
            # Calculate similarities
            similarities = []
            for memory in memories:
                if memory.embedding:
                    try:
                        # Calculate cosine similarity
                        similarity = np.dot(query_embedding, memory.embedding) / (
                            np.linalg.norm(query_embedding) * np.linalg.norm(memory.embedding)
                        )
                        similarities.append((memory, float(similarity)))
                    except:
                        similarities.append((memory, 0.0))
                else:
                    similarities.append((memory, 0.0))
            
            # Sort by similarity and relevance
            similarities.sort(key=lambda x: (x[1] * x[0].relevance_score), reverse=True)
            
            # Update access counts and return results
            results = []
            for memory, similarity in similarities[:limit]:
                memory.access_count += 1
                memory.last_accessed = datetime.utcnow()
                
                results.append({
                    'id': memory.id,
                    'key': memory.memory_key,
                    'content': memory.memory_value,
                    'type': memory.memory_type,
                    'confidence': float(memory.confidence_score),
                    'relevance': float(memory.relevance_score),
                    'similarity': similarity,
                    'tags': memory.tags or [],
                    'context_hint': memory.context_hint or '',
                    'access_count': memory.access_count,
                    'created_at': memory.created_at.isoformat(),
                    'last_accessed': memory.last_accessed.isoformat() if memory.last_accessed else None
                })
            
            db.session.commit()
            return results
            
        except Exception as e:
            print(f"Error searching memories: {str(e)}")
            return self.keyword_search_memories(company_employee_id, query, memory_types, limit)
    
    def keyword_search_memories(self, company_employee_id: str, query: str, 
                               memory_types: List[str] = None, limit: int = 10) -> List[Dict]:
        """Fallback keyword-based memory search"""
        try:
            query_filter = EmployeeMemory.query.filter_by(company_employee_id=company_employee_id)
            
            # Add text search
            search_terms = query.lower().split()
            for term in search_terms:
                query_filter = query_filter.filter(
                    db.or_(
                        EmployeeMemory.memory_key.ilike(f'%{term}%'),
                        EmployeeMemory.memory_value.ilike(f'%{term}%'),
                        EmployeeMemory.tags.contains([term])
                    )
                )
            
            if memory_types:
                query_filter = query_filter.filter(EmployeeMemory.memory_type.in_(memory_types))
            
            memories = query_filter.order_by(
                EmployeeMemory.relevance_score.desc(),
                EmployeeMemory.confidence_score.desc()
            ).limit(limit).all()
            
            results = []
            for memory in memories:
                memory.access_count += 1
                memory.last_accessed = datetime.utcnow()
                
                results.append({
                    'id': memory.id,
                    'key': memory.memory_key,
                    'content': memory.memory_value,
                    'type': memory.memory_type,
                    'confidence': float(memory.confidence_score),
                    'relevance': float(memory.relevance_score),
                    'similarity': 0.5,  # Default similarity for keyword search
                    'tags': memory.tags or [],
                    'context_hint': memory.context_hint or '',
                    'access_count': memory.access_count,
                    'created_at': memory.created_at.isoformat(),
                    'last_accessed': memory.last_accessed.isoformat() if memory.last_accessed else None
                })
            
            db.session.commit()
            return results
            
        except Exception as e:
            print(f"Error in keyword search: {str(e)}")
            return []
    
    def get_contextual_memories(self, company_employee_id: str, current_message: str, 
                               conversation_history: List[Dict], limit: int = 5) -> List[Dict]:
        """Get contextually relevant memories for the current conversation"""
        try:
            # Analyze current context to determine what memories might be relevant
            context_analysis_prompt = f"""
Analyze the current conversation context and determine what types of memories would be most relevant.

Current message: {current_message}

Recent conversation history:
{json.dumps(conversation_history[-3:], indent=2)}

Based on this context, what information about the user would be most helpful to remember?
Consider:
1. What topics are being discussed?
2. What user preferences might be relevant?
3. What past context might inform the response?
4. What goals or objectives might be relevant?

Return a JSON object with search queries and memory types:
{{
    "search_queries": ["query1", "query2", "query3"],
    "memory_types": ["FACTS", "PREFERENCES", "CONTEXT"],
    "priority": "high|medium|low"
}}
"""
            
            response = self.openai_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": context_analysis_prompt}],
                temperature=0.1
            )
            
            analysis = json.loads(response.choices[0].message.content)
            
            # Search for relevant memories
            all_memories = []
            for query in analysis.get('search_queries', [current_message]):
                memories = self.search_memories(
                    company_employee_id, 
                    query, 
                    analysis.get('memory_types'), 
                    limit=3
                )
                all_memories.extend(memories)
            
            # Remove duplicates and sort by relevance
            seen_ids = set()
            unique_memories = []
            for memory in all_memories:
                if memory['id'] not in seen_ids:
                    seen_ids.add(memory['id'])
                    unique_memories.append(memory)
            
            # Sort by combined score (similarity * relevance * recency)
            def memory_score(memory):
                recency_factor = 1.0
                if memory.get('last_accessed'):
                    days_since_access = (datetime.utcnow() - datetime.fromisoformat(memory['last_accessed'])).days
                    recency_factor = max(0.1, 1.0 - (days_since_access / 30))  # Decay over 30 days
                
                return (memory['similarity'] * memory['relevance'] * recency_factor)
            
            unique_memories.sort(key=memory_score, reverse=True)
            
            return unique_memories[:limit]
            
        except Exception as e:
            print(f"Error getting contextual memories: {str(e)}")
            # Fallback to simple search
            return self.search_memories(company_employee_id, current_message, limit=limit)
    
    def consolidate_memories(self, company_employee_id: str) -> int:
        """Consolidate and clean up memories to prevent information overload"""
        try:
            # Get all memories for the employee
            memories = EmployeeMemory.query.filter_by(
                company_employee_id=company_employee_id
            ).order_by(EmployeeMemory.created_at.desc()).all()
            
            if len(memories) < 100:  # No need to consolidate yet
                return 0
            
            # Group similar memories
            consolidation_prompt = f"""
Analyze the following memories and identify groups that can be consolidated:

{json.dumps([{
    'id': m.id,
    'key': m.memory_key,
    'content': m.memory_value,
    'type': m.memory_type,
    'confidence': float(m.confidence_score),
    'access_count': m.access_count
} for m in memories[:50]], indent=2)}

Identify memories that:
1. Contain duplicate or very similar information
2. Can be merged into more comprehensive memories
3. Are outdated or contradicted by newer information
4. Have very low confidence or relevance scores

Return a JSON object with consolidation actions:
{{
    "consolidations": [
        {{
            "action": "merge|delete|update",
            "memory_ids": [1, 2, 3],
            "new_memory": {{
                "key": "consolidated_key",
                "content": "consolidated_content",
                "type": "FACTS",
                "confidence": 0.9
            }}
        }}
    ]
}}
"""
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": consolidation_prompt}],
                temperature=0.1
            )
            
            consolidation_plan = json.loads(response.choices[0].message.content)
            
            consolidated_count = 0
            for action in consolidation_plan.get('consolidations', []):
                if action['action'] == 'merge':
                    # Create new consolidated memory
                    new_memory_data = action['new_memory']
                    if self.store_memory(company_employee_id, new_memory_data):
                        # Delete old memories
                        for memory_id in action['memory_ids']:
                            memory = EmployeeMemory.query.get(memory_id)
                            if memory:
                                db.session.delete(memory)
                        consolidated_count += len(action['memory_ids'])
                
                elif action['action'] == 'delete':
                    # Delete low-value memories
                    for memory_id in action['memory_ids']:
                        memory = EmployeeMemory.query.get(memory_id)
                        if memory and memory.access_count < 2:  # Only delete rarely accessed
                            db.session.delete(memory)
                            consolidated_count += 1
            
            db.session.commit()
            return consolidated_count
            
        except Exception as e:
            print(f"Error consolidating memories: {str(e)}")
            db.session.rollback()
            return 0
    
    def get_memory_summary(self, company_employee_id: str) -> Dict:
        """Get a summary of the employee's memory state"""
        try:
            memories = EmployeeMemory.query.filter_by(
                company_employee_id=company_employee_id
            ).all()
            
            if not memories:
                return {
                    'total_memories': 0,
                    'memory_types': {},
                    'avg_confidence': 0,
                    'avg_relevance': 0,
                    'most_accessed': [],
                    'recent_memories': []
                }
            
            # Calculate statistics
            memory_types = {}
            total_confidence = 0
            total_relevance = 0
            
            for memory in memories:
                memory_type = memory.memory_type
                memory_types[memory_type] = memory_types.get(memory_type, 0) + 1
                total_confidence += memory.confidence_score
                total_relevance += memory.relevance_score
            
            # Get most accessed memories
            most_accessed = sorted(memories, key=lambda m: m.access_count, reverse=True)[:5]
            
            # Get recent memories
            recent_memories = sorted(memories, key=lambda m: m.created_at, reverse=True)[:5]
            
            return {
                'total_memories': len(memories),
                'memory_types': memory_types,
                'avg_confidence': total_confidence / len(memories),
                'avg_relevance': total_relevance / len(memories),
                'most_accessed': [{
                    'key': m.memory_key,
                    'content': m.memory_value[:100] + '...' if len(m.memory_value) > 100 else m.memory_value,
                    'access_count': m.access_count
                } for m in most_accessed],
                'recent_memories': [{
                    'key': m.memory_key,
                    'content': m.memory_value[:100] + '...' if len(m.memory_value) > 100 else m.memory_value,
                    'created_at': m.created_at.isoformat()
                } for m in recent_memories]
            }
            
        except Exception as e:
            print(f"Error getting memory summary: {str(e)}")
            return {'error': str(e)}

# Global memory service instance
memory_service = AdvancedMemoryService()

