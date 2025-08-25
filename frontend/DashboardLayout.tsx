import React from 'react';
import Link from 'next/link';

interface DashboardLayoutProps {
  children: React.ReactNode;
}

const DashboardLayout: React.FC<DashboardLayoutProps> = ({ children }) => {
  return (
    <div className="flex h-screen bg-gray-100">
      {/* Sidebar */}
      <aside className="w-64 bg-white shadow-md p-4">
        <div className="text-2xl font-bold text-blue-600 mb-8">AI WorkForce</div>
        <nav>
          <ul>
            <li className="mb-4">
              <Link href="/dashboard" className="text-gray-700 hover:text-blue-600 font-medium">
                الرئيسية
              </Link>
            </li>
            <li className="mb-4">
              <Link href="/dashboard/employees" className="text-gray-700 hover:text-blue-600 font-medium">
                موظفو الذكاء الاصطناعي
              </Link>
            </li>
            <li className="mb-4">
              <Link href="/dashboard/chat" className="text-gray-700 hover:text-blue-600 font-medium">
                الدردشة
              </Link>
            </li>
            <li className="mb-4">
              <Link href="/dashboard/reports" className="text-gray-700 hover:text-blue-600 font-medium">
                التقارير
              </Link>
            </li>
            <li className="mb-4">
              <Link href="/dashboard/settings" className="text-gray-700 hover:text-blue-600 font-medium">
                الإعدادات
              </Link>
            </li>
          </ul>
        </nav>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto p-6">
        {children}
      </main>
    </div>
  );
};

export default DashboardLayout;


