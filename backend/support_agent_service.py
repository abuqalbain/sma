import openai
import json
import os
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from src.models.database import (db, Company, User, CompanyEmployee, UsageStats, 
                                ActivityLog, Message, Conversation, SupportTicket)
from src.services.ai_service import ai_service
from src.services.memory_service import memory_service
import asyncio
from threading import Thread
import time

class SupportAgentService:
    """AI-powered support agent for customer health monitoring and technical support"""
    
    def __init__(self):
        self.openai_client = openai.OpenAI(
            api_key=os.getenv('OPENAI_API_KEY'),
            base_url=os.getenv('OPENAI_API_BASE', 'https://api.openai.com/v1')
        )
        self.monitoring_active = False
        self.monitoring_thread = None
        
    def start_monitoring(self):
        """Start the continuous monitoring service"""
        if not self.monitoring_active:
            self.monitoring_active = True
            self.monitoring_thread = Thread(target=self._monitoring_loop, daemon=True)
            self.monitoring_thread.start()
            print("Support agent monitoring started")
    
    def stop_monitoring(self):
        """Stop the monitoring service"""
        self.monitoring_active = False
        if self.monitoring_thread:
            self.monitoring_thread.join()
        print("Support agent monitoring stopped")
    
    def _monitoring_loop(self):
        """Main monitoring loop that runs continuously"""
        while self.monitoring_active:
            try:
                # Run health checks every 5 minutes
                self.perform_health_checks()
                
                # Process support tickets every 2 minutes
                self.process_support_tickets()
                
                # Generate proactive insights every 30 minutes
                if datetime.now().minute % 30 == 0:
                    self.generate_proactive_insights()
                
                # Sleep for 1 minute before next iteration
                time.sleep(60)
                
            except Exception as e:
                print(f"Error in monitoring loop: {str(e)}")
                time.sleep(60)  # Continue monitoring even if there's an error
    
    def perform_health_checks(self):
        """Perform comprehensive health checks on all companies"""
        try:
            companies = Company.query.filter_by(subscription_status='active').all()
            
            for company in companies:
                health_score = self.calculate_company_health(company.id)
                
                if health_score['overall_score'] < 0.7:  # Health score below 70%
                    self.create_health_alert(company.id, health_score)
                
                # Check for specific issues
                self.check_usage_anomalies(company.id)
                self.check_error_rates(company.id)
                self.check_user_engagement(company.id)
                
        except Exception as e:
            print(f"Error performing health checks: {str(e)}")
    
    def calculate_company_health(self, company_id: str) -> Dict[str, Any]:
        """Calculate comprehensive health score for a company"""
        try:
            # Get data for the last 7 days
            end_date = datetime.now().date()
            start_date = end_date - timedelta(days=7)
            
            # Usage metrics
            usage_stats = db.session.query(
                db.func.sum(UsageStats.messages_count).label('total_messages'),
                db.func.sum(UsageStats.tokens_used).label('total_tokens'),
                db.func.sum(UsageStats.cost_usd).label('total_cost'),
                db.func.avg(UsageStats.messages_count).label('avg_daily_messages')
            ).filter(
                UsageStats.company_id == company_id,
                UsageStats.date >= start_date,
                UsageStats.date <= end_date
            ).first()
            
            # Error rate (non-compliant responses)
            total_responses = db.session.query(db.func.count(Message.id)).join(
                Conversation
            ).join(CompanyEmployee).filter(
                CompanyEmployee.company_id == company_id,
                Message.role == 'assistant',
                Message.created_at >= start_date
            ).scalar() or 0
            
            error_responses = db.session.query(db.func.count(Message.id)).join(
                Conversation
            ).join(CompanyEmployee).filter(
                CompanyEmployee.company_id == company_id,
                Message.role == 'assistant',
                Message.metadata['compliant'].astext.cast(db.Boolean) == False,
                Message.created_at >= start_date
            ).scalar() or 0
            
            error_rate = (error_responses / total_responses) if total_responses > 0 else 0
            
            # User engagement
            active_users = db.session.query(db.func.count(db.distinct(User.id))).join(
                Conversation
            ).join(CompanyEmployee).join(Message).filter(
                CompanyEmployee.company_id == company_id,
                Message.role == 'user',
                Message.created_at >= start_date
            ).scalar() or 0
            
            total_users = User.query.filter_by(company_id=company_id).count()
            engagement_rate = (active_users / total_users) if total_users > 0 else 0
            
            # Cost efficiency
            avg_cost_per_message = (usage_stats.total_cost / usage_stats.total_messages) if usage_stats.total_messages else 0
            
            # Calculate component scores (0-1 scale)
            usage_score = min(1.0, (usage_stats.avg_daily_messages or 0) / 100)  # Normalize to 100 messages/day
            quality_score = 1.0 - error_rate
            engagement_score = engagement_rate
            efficiency_score = max(0, 1.0 - (avg_cost_per_message / 0.1))  # Normalize to $0.10 per message
            
            # Overall health score (weighted average)
            overall_score = (
                usage_score * 0.25 +
                quality_score * 0.35 +
                engagement_score * 0.25 +
                efficiency_score * 0.15
            )
            
            return {
                'overall_score': overall_score,
                'usage_score': usage_score,
                'quality_score': quality_score,
                'engagement_score': engagement_score,
                'efficiency_score': efficiency_score,
                'metrics': {
                    'total_messages': int(usage_stats.total_messages or 0),
                    'avg_daily_messages': float(usage_stats.avg_daily_messages or 0),
                    'error_rate': error_rate,
                    'engagement_rate': engagement_rate,
                    'avg_cost_per_message': avg_cost_per_message,
                    'active_users': active_users,
                    'total_users': total_users
                }
            }
            
        except Exception as e:
            print(f"Error calculating company health: {str(e)}")
            return {'overall_score': 0.5, 'error': str(e)}
    
    def create_health_alert(self, company_id: str, health_score: Dict):
        """Create a health alert for low-performing companies"""
        try:
            company = Company.query.get(company_id)
            if not company:
                return
            
            # Generate alert message
            alert_prompt = f"""
Based on the following health metrics for company "{company.name}", generate a proactive support message:

Health Score: {health_score['overall_score']:.2f} (Below 70% threshold)
Usage Score: {health_score['usage_score']:.2f}
Quality Score: {health_score['quality_score']:.2f}
Engagement Score: {health_score['engagement_score']:.2f}
Efficiency Score: {health_score['efficiency_score']:.2f}

Metrics:
- Total Messages: {health_score['metrics']['total_messages']}
- Average Daily Messages: {health_score['metrics']['avg_daily_messages']:.1f}
- Error Rate: {health_score['metrics']['error_rate']:.2%}
- User Engagement: {health_score['metrics']['engagement_rate']:.2%}
- Cost per Message: ${health_score['metrics']['avg_cost_per_message']:.4f}

Generate a helpful, professional message that:
1. Identifies the main areas of concern
2. Provides specific, actionable recommendations
3. Offers assistance and next steps
4. Maintains a supportive, solution-focused tone

The message should be suitable for sending to the company's admin users.
"""
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": alert_prompt}],
                temperature=0.3
            )
            
            alert_message = response.choices[0].message.content
            
            # Create support ticket
            ticket = SupportTicket(
                company_id=company_id,
                title=f"Health Alert: Performance Below Optimal Levels",
                description=alert_message,
                priority='medium',
                category='health_monitoring',
                status='open',
                metadata={
                    'health_score': health_score,
                    'auto_generated': True,
                    'alert_type': 'health_check'
                }
            )
            
            db.session.add(ticket)
            db.session.commit()
            
            # Notify company admins
            self.notify_company_admins(company_id, "Health Alert", alert_message)
            
        except Exception as e:
            print(f"Error creating health alert: {str(e)}")
    
    def check_usage_anomalies(self, company_id: str):
        """Check for unusual usage patterns"""
        try:
            # Get usage data for the last 14 days
            end_date = datetime.now().date()
            start_date = end_date - timedelta(days=14)
            
            daily_usage = db.session.query(
                UsageStats.date,
                db.func.sum(UsageStats.messages_count).label('messages'),
                db.func.sum(UsageStats.cost_usd).label('cost')
            ).filter(
                UsageStats.company_id == company_id,
                UsageStats.date >= start_date,
                UsageStats.date <= end_date
            ).group_by(UsageStats.date).order_by(UsageStats.date).all()
            
            if len(daily_usage) < 7:  # Need at least a week of data
                return
            
            # Calculate averages and detect anomalies
            messages = [day.messages for day in daily_usage]
            costs = [day.cost for day in daily_usage]
            
            avg_messages = sum(messages) / len(messages)
            avg_cost = sum(costs) / len(costs)
            
            # Check for significant spikes (>200% of average)
            for day in daily_usage[-3:]:  # Check last 3 days
                if day.messages > avg_messages * 2:
                    self.create_anomaly_alert(
                        company_id, 
                        'usage_spike', 
                        f"Message volume spike detected: {day.messages} messages on {day.date} (avg: {avg_messages:.1f})"
                    )
                
                if day.cost > avg_cost * 2:
                    self.create_anomaly_alert(
                        company_id, 
                        'cost_spike', 
                        f"Cost spike detected: ${day.cost:.2f} on {day.date} (avg: ${avg_cost:.2f})"
                    )
            
        except Exception as e:
            print(f"Error checking usage anomalies: {str(e)}")
    
    def check_error_rates(self, company_id: str):
        """Check for high error rates in AI responses"""
        try:
            # Check error rate for the last 24 hours
            yesterday = datetime.now() - timedelta(days=1)
            
            total_responses = db.session.query(db.func.count(Message.id)).join(
                Conversation
            ).join(CompanyEmployee).filter(
                CompanyEmployee.company_id == company_id,
                Message.role == 'assistant',
                Message.created_at >= yesterday
            ).scalar() or 0
            
            if total_responses < 10:  # Need minimum responses to calculate meaningful rate
                return
            
            error_responses = db.session.query(db.func.count(Message.id)).join(
                Conversation
            ).join(CompanyEmployee).filter(
                CompanyEmployee.company_id == company_id,
                Message.role == 'assistant',
                Message.metadata['compliant'].astext.cast(db.Boolean) == False,
                Message.created_at >= yesterday
            ).scalar() or 0
            
            error_rate = error_responses / total_responses
            
            if error_rate > 0.1:  # More than 10% error rate
                self.create_anomaly_alert(
                    company_id,
                    'high_error_rate',
                    f"High error rate detected: {error_rate:.1%} ({error_responses}/{total_responses} responses)"
                )
                
        except Exception as e:
            print(f"Error checking error rates: {str(e)}")
    
    def check_user_engagement(self, company_id: str):
        """Check for declining user engagement"""
        try:
            # Compare last 7 days with previous 7 days
            end_date = datetime.now().date()
            current_start = end_date - timedelta(days=7)
            previous_start = end_date - timedelta(days=14)
            previous_end = end_date - timedelta(days=7)
            
            # Current period engagement
            current_users = db.session.query(db.func.count(db.distinct(User.id))).join(
                Conversation
            ).join(CompanyEmployee).join(Message).filter(
                CompanyEmployee.company_id == company_id,
                Message.role == 'user',
                Message.created_at >= current_start
            ).scalar() or 0
            
            # Previous period engagement
            previous_users = db.session.query(db.func.count(db.distinct(User.id))).join(
                Conversation
            ).join(CompanyEmployee).join(Message).filter(
                CompanyEmployee.company_id == company_id,
                Message.role == 'user',
                Message.created_at >= previous_start,
                Message.created_at < previous_end
            ).scalar() or 0
            
            if previous_users > 0:
                engagement_change = (current_users - previous_users) / previous_users
                
                if engagement_change < -0.3:  # 30% decline in engagement
                    self.create_anomaly_alert(
                        company_id,
                        'engagement_decline',
                        f"User engagement declined by {abs(engagement_change):.1%} ({current_users} vs {previous_users} active users)"
                    )
                    
        except Exception as e:
            print(f"Error checking user engagement: {str(e)}")
    
    def create_anomaly_alert(self, company_id: str, alert_type: str, description: str):
        """Create an alert for detected anomalies"""
        try:
            ticket = SupportTicket(
                company_id=company_id,
                title=f"Anomaly Detected: {alert_type.replace('_', ' ').title()}",
                description=description,
                priority='high' if 'spike' in alert_type else 'medium',
                category='anomaly_detection',
                status='open',
                metadata={
                    'alert_type': alert_type,
                    'auto_generated': True,
                    'detection_time': datetime.utcnow().isoformat()
                }
            )
            
            db.session.add(ticket)
            db.session.commit()
            
        except Exception as e:
            print(f"Error creating anomaly alert: {str(e)}")
    
    def process_support_tickets(self):
        """Process open support tickets and provide AI assistance"""
        try:
            # Get open tickets that need AI assistance
            tickets = SupportTicket.query.filter_by(
                status='open'
            ).filter(
                SupportTicket.ai_response.is_(None)
            ).limit(10).all()
            
            for ticket in tickets:
                ai_response = self.generate_support_response(ticket)
                if ai_response:
                    ticket.ai_response = ai_response
                    ticket.updated_at = datetime.utcnow()
            
            db.session.commit()
            
        except Exception as e:
            print(f"Error processing support tickets: {str(e)}")
    
    def generate_support_response(self, ticket: SupportTicket) -> str:
        """Generate AI-powered support response for a ticket"""
        try:
            # Get company context
            company = Company.query.get(ticket.company_id)
            if not company:
                return ""
            
            # Get recent company health data
            health_score = self.calculate_company_health(ticket.company_id)
            
            support_prompt = f"""
You are an AI support agent for an AI workforce platform. Generate a helpful support response for the following ticket:

Company: {company.name}
Ticket Title: {ticket.title}
Description: {ticket.description}
Priority: {ticket.priority}
Category: {ticket.category}

Company Health Context:
- Overall Health Score: {health_score.get('overall_score', 0):.2f}
- Recent Metrics: {json.dumps(health_score.get('metrics', {}), indent=2)}

Generate a response that:
1. Acknowledges the issue professionally
2. Provides specific, actionable solutions
3. Includes relevant best practices
4. Offers next steps or escalation if needed
5. Maintains a helpful, solution-focused tone

If this is an auto-generated health alert, focus on optimization recommendations.
If this is a user-reported issue, focus on troubleshooting and resolution.
"""
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": support_prompt}],
                temperature=0.3
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            print(f"Error generating support response: {str(e)}")
            return ""
    
    def generate_proactive_insights(self):
        """Generate proactive insights and recommendations for companies"""
        try:
            companies = Company.query.filter_by(subscription_status='active').limit(5).all()
            
            for company in companies:
                insights = self.analyze_company_performance(company.id)
                if insights:
                    self.create_insights_ticket(company.id, insights)
                    
        except Exception as e:
            print(f"Error generating proactive insights: {str(e)}")
    
    def analyze_company_performance(self, company_id: str) -> str:
        """Analyze company performance and generate insights"""
        try:
            # Get comprehensive data for analysis
            end_date = datetime.now().date()
            start_date = end_date - timedelta(days=30)
            
            # Usage trends
            usage_trend = db.session.query(
                UsageStats.date,
                db.func.sum(UsageStats.messages_count).label('messages'),
                db.func.sum(UsageStats.cost_usd).label('cost')
            ).filter(
                UsageStats.company_id == company_id,
                UsageStats.date >= start_date
            ).group_by(UsageStats.date).order_by(UsageStats.date).all()
            
            # Employee performance
            employee_performance = db.session.query(
                CompanyEmployee.id,
                db.func.sum(UsageStats.messages_count).label('messages'),
                db.func.avg(UsageStats.cost_usd / db.func.nullif(UsageStats.messages_count, 0)).label('avg_cost_per_message')
            ).join(UsageStats).filter(
                UsageStats.company_id == company_id,
                UsageStats.date >= start_date
            ).group_by(CompanyEmployee.id).all()
            
            # Get employee details
            employees = {emp.id: emp for emp in CompanyEmployee.query.filter_by(company_id=company_id)}
            
            analysis_prompt = f"""
Analyze the following performance data and generate actionable insights:

Usage Trend (last 30 days):
{json.dumps([{'date': str(day.date), 'messages': day.messages, 'cost': float(day.cost)} for day in usage_trend], indent=2)}

Employee Performance:
{json.dumps([{
    'employee_name': employees[perf.id].nickname or employees[perf.id].defined_employee.name,
    'specialization': employees[perf.id].defined_employee.specialization,
    'messages': perf.messages,
    'avg_cost_per_message': float(perf.avg_cost_per_message or 0)
} for perf in employee_performance if perf.id in employees], indent=2)}

Generate insights that include:
1. Performance trends and patterns
2. Cost optimization opportunities
3. Usage optimization recommendations
4. Employee utilization insights
5. Potential areas for improvement

Focus on actionable, specific recommendations that can improve efficiency and ROI.
"""
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": analysis_prompt}],
                temperature=0.3
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            print(f"Error analyzing company performance: {str(e)}")
            return ""
    
    def create_insights_ticket(self, company_id: str, insights: str):
        """Create a ticket with proactive insights"""
        try:
            ticket = SupportTicket(
                company_id=company_id,
                title="Monthly Performance Insights & Recommendations",
                description=insights,
                priority='low',
                category='insights',
                status='open',
                metadata={
                    'auto_generated': True,
                    'insight_type': 'monthly_analysis',
                    'generated_at': datetime.utcnow().isoformat()
                }
            )
            
            db.session.add(ticket)
            db.session.commit()
            
        except Exception as e:
            print(f"Error creating insights ticket: {str(e)}")
    
    def notify_company_admins(self, company_id: str, subject: str, message: str):
        """Notify company administrators about important alerts"""
        try:
            # Get company admin users
            admin_users = User.query.filter_by(
                company_id=company_id,
                role='admin'
            ).all()
            
            # In a real implementation, this would send emails or in-app notifications
            # For now, we'll log the notification
            for admin in admin_users:
                print(f"NOTIFICATION to {admin.email}: {subject}")
                print(f"Message: {message}")
                
                # Log the notification
                from src.middleware.security import SecurityMiddleware
                SecurityMiddleware.log_activity(
                    admin.id, company_id, 'notification_sent',
                    details={
                        'subject': subject,
                        'message': message[:200] + '...' if len(message) > 200 else message,
                        'notification_type': 'support_alert'
                    }
                )
                
        except Exception as e:
            print(f"Error notifying company admins: {str(e)}")
    
    def handle_support_chat(self, company_id: str, user_message: str, 
                           conversation_history: List[Dict] = None) -> str:
        """Handle direct support chat with users"""
        try:
            # Get company context
            company = Company.query.get(company_id)
            health_score = self.calculate_company_health(company_id)
            
            # Get recent tickets for context
            recent_tickets = SupportTicket.query.filter_by(
                company_id=company_id
            ).order_by(SupportTicket.created_at.desc()).limit(3).all()
            
            support_chat_prompt = f"""
You are a helpful AI support agent for {company.name if company else 'the company'}. 
Respond to the user's question with helpful, accurate information.

Company Health Score: {health_score.get('overall_score', 0):.2f}

Recent Support Context:
{json.dumps([{
    'title': ticket.title,
    'category': ticket.category,
    'status': ticket.status
} for ticket in recent_tickets], indent=2)}

Conversation History:
{json.dumps(conversation_history or [], indent=2)}

User Message: {user_message}

Provide a helpful, professional response that:
1. Directly addresses the user's question
2. Provides specific, actionable guidance
3. References relevant platform features or best practices
4. Offers to escalate to human support if needed
5. Maintains a friendly, supportive tone

If the question is about platform performance or issues, reference the health metrics appropriately.
"""
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": support_chat_prompt}],
                temperature=0.4
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            print(f"Error handling support chat: {str(e)}")
            return "I apologize, but I'm experiencing technical difficulties. Please try again or contact our support team directly."

# Global support agent service instance
support_agent = SupportAgentService()

