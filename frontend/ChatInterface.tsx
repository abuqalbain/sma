'use client';

import React, { useState, useRef, useEffect } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { Badge } from '@/components/ui/badge';
import { Send, Bot, User, Clock, CheckCircle, AlertCircle } from 'lucide-react';

interface Message {
  id: string;
  sender: 'user' | 'ai';
  text: string;
  timestamp: Date;
  status?: 'sending' | 'sent' | 'error';
  employeeId?: string;
}

interface AIEmployee {
  id: string;
  name: string;
  specialization: string;
  avatar: string;
  status: 'online' | 'busy' | 'offline';
  description: string;
}

const aiEmployees: AIEmployee[] = [
  {
    id: 'accountant',
    name: 'أحمد المحاسب',
    specialization: 'محاسبة ومالية',
    avatar: '/avatars/accountant.png',
    status: 'online',
    description: 'خبير في المحاسبة والتحليل المالي والضرائب'
  },
  {
    id: 'sales',
    name: 'سارة المبيعات',
    specialization: 'مبيعات وتسويق',
    avatar: '/avatars/sales.png',
    status: 'online',
    description: 'متخصصة في استراتيجيات المبيعات وإدارة العملاء'
  },
  {
    id: 'marketing',
    name: 'محمد التسويق',
    specialization: 'تسويق رقمي',
    avatar: '/avatars/marketing.png',
    status: 'busy',
    description: 'خبير في التسويق الرقمي ووسائل التواصل الاجتماعي'
  },
  {
    id: 'hr',
    name: 'فاطمة الموارد البشرية',
    specialization: 'موارد بشرية',
    avatar: '/avatars/hr.png',
    status: 'online',
    description: 'متخصصة في إدارة الموارد البشرية والتوظيف'
  }
];

const ChatInterface: React.FC = () => {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '1',
      sender: 'ai',
      text: 'مرحباً! أنا أحمد، محاسبك الذكي. كيف يمكنني مساعدتك اليوم؟',
      timestamp: new Date(),
      employeeId: 'accountant'
    },
  ]);
  const [inputMessage, setInputMessage] = useState('');
  const [selectedEmployee, setSelectedEmployee] = useState('accountant');
  const [isTyping, setIsTyping] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSendMessage = async () => {
    if (inputMessage.trim() === '') return;

    const newMessage: Message = {
      id: String(Date.now()),
      sender: 'user',
      text: inputMessage,
      timestamp: new Date(),
      status: 'sending'
    };

    setMessages(prev => [...prev, newMessage]);
    setInputMessage('');
    setIsTyping(true);

    // Simulate API call
    setTimeout(() => {
      setMessages(prev => 
        prev.map(msg => 
          msg.id === newMessage.id 
            ? { ...msg, status: 'sent' }
            : msg
        )
      );
    }, 500);

    // Simulate AI response
    setTimeout(() => {
      const selectedEmp = aiEmployees.find(emp => emp.id === selectedEmployee);
      const aiResponse: Message = {
        id: String(Date.now() + 1),
        sender: 'ai',
        text: `شكراً لك على سؤالك: "${inputMessage}". أنا ${selectedEmp?.name} وسأساعدك في ${selectedEmp?.specialization}. هذا رد تجريبي من الذكاء الاصطناعي.`,
        timestamp: new Date(),
        employeeId: selectedEmployee
      };
      setMessages(prev => [...prev, aiResponse]);
      setIsTyping(false);
    }, 2000);
  };

  const handleEmployeeChange = (employeeId: string) => {
    setSelectedEmployee(employeeId);
    const selectedEmp = aiEmployees.find(emp => emp.id === employeeId);
    if (selectedEmp) {
      const welcomeMessage: Message = {
        id: String(Date.now()),
        sender: 'ai',
        text: `مرحباً! أنا ${selectedEmp.name}، ${selectedEmp.description}. كيف يمكنني مساعدتك؟`,
        timestamp: new Date(),
        employeeId: employeeId
      };
      setMessages(prev => [...prev, welcomeMessage]);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'online': return 'bg-green-500';
      case 'busy': return 'bg-yellow-500';
      case 'offline': return 'bg-gray-500';
      default: return 'bg-gray-500';
    }
  };

  const selectedEmp = aiEmployees.find(emp => emp.id === selectedEmployee);

  return (
    <div className="flex h-full gap-6">
      {/* Chat Area */}
      <Card className="flex-1 flex flex-col">
        <CardHeader className="border-b">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Avatar className="h-10 w-10">
                <AvatarImage src={selectedEmp?.avatar} />
                <AvatarFallback>
                  <Bot className="h-5 w-5" />
                </AvatarFallback>
              </Avatar>
              <div>
                <CardTitle className="text-lg">{selectedEmp?.name}</CardTitle>
                <div className="flex items-center gap-2">
                  <div className={`w-2 h-2 rounded-full ${getStatusColor(selectedEmp?.status || 'offline')}`} />
                  <span className="text-sm text-muted-foreground">{selectedEmp?.specialization}</span>
                </div>
              </div>
            </div>
            <Badge variant={selectedEmp?.status === 'online' ? 'default' : 'secondary'}>
              {selectedEmp?.status === 'online' ? 'متاح' : selectedEmp?.status === 'busy' ? 'مشغول' : 'غير متاح'}
            </Badge>
          </div>
        </CardHeader>

        <CardContent className="flex-1 flex flex-col p-0">
          <ScrollArea className="flex-1 p-4">
            <div className="space-y-4">
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div className={`flex items-start gap-2 max-w-[70%] ${msg.sender === 'user' ? 'flex-row-reverse' : 'flex-row'}`}>
                    <Avatar className="h-8 w-8">
                      {msg.sender === 'user' ? (
                        <AvatarFallback>
                          <User className="h-4 w-4" />
                        </AvatarFallback>
                      ) : (
                        <>
                          <AvatarImage src={selectedEmp?.avatar} />
                          <AvatarFallback>
                            <Bot className="h-4 w-4" />
                          </AvatarFallback>
                        </>
                      )}
                    </Avatar>
                    <div className={`rounded-lg p-3 ${
                      msg.sender === 'user' 
                        ? 'bg-blue-500 text-white' 
                        : 'bg-gray-100 text-gray-900'
                    }`}>
                      <p className="text-sm">{msg.text}</p>
                      <div className={`flex items-center gap-1 mt-1 text-xs ${
                        msg.sender === 'user' ? 'text-blue-100' : 'text-gray-500'
                      }`}>
                        <Clock className="h-3 w-3" />
                        <span>{msg.timestamp.toLocaleTimeString('ar-SA', { hour: '2-digit', minute: '2-digit' })}</span>
                        {msg.sender === 'user' && msg.status && (
                          <>
                            {msg.status === 'sending' && <Clock className="h-3 w-3" />}
                            {msg.status === 'sent' && <CheckCircle className="h-3 w-3" />}
                            {msg.status === 'error' && <AlertCircle className="h-3 w-3" />}
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
              {isTyping && (
                <div className="flex justify-start">
                  <div className="flex items-center gap-2">
                    <Avatar className="h-8 w-8">
                      <AvatarImage src={selectedEmp?.avatar} />
                      <AvatarFallback>
                        <Bot className="h-4 w-4" />
                      </AvatarFallback>
                    </Avatar>
                    <div className="bg-gray-100 rounded-lg p-3">
                      <div className="flex space-x-1">
                        <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"></div>
                        <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0.1s' }}></div>
                        <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0.2s' }}></div>
                      </div>
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          </ScrollArea>

          {/* Message Input */}
          <div className="border-t p-4">
            <div className="flex gap-2">
              <Input
                placeholder="اكتب رسالتك هنا..."
                value={inputMessage}
                onChange={(e) => setInputMessage(e.target.value)}
                onKeyPress={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSendMessage();
                  }
                }}
                className="flex-1"
              />
              <Button 
                onClick={handleSendMessage}
                disabled={!inputMessage.trim() || isTyping}
                size="icon"
              >
                <Send className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Employee Selection Sidebar */}
      <Card className="w-80">
        <CardHeader>
          <CardTitle>موظفو الذكاء الاصطناعي</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {aiEmployees.map((employee) => (
            <div
              key={employee.id}
              className={`p-3 rounded-lg border cursor-pointer transition-colors ${
                selectedEmployee === employee.id 
                  ? 'border-blue-500 bg-blue-50' 
                  : 'border-gray-200 hover:border-gray-300'
              }`}
              onClick={() => handleEmployeeChange(employee.id)}
            >
              <div className="flex items-center gap-3">
                <Avatar className="h-10 w-10">
                  <AvatarImage src={employee.avatar} />
                  <AvatarFallback>
                    <Bot className="h-5 w-5" />
                  </AvatarFallback>
                </Avatar>
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <h3 className="font-medium text-sm">{employee.name}</h3>
                    <div className={`w-2 h-2 rounded-full ${getStatusColor(employee.status)}`} />
                  </div>
                  <p className="text-xs text-muted-foreground">{employee.specialization}</p>
                </div>
              </div>
              <p className="text-xs text-muted-foreground mt-2">{employee.description}</p>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
};

export default ChatInterface;

