import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

const Navbar = ({ title }) => {
  const navigate = useNavigate();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const dropdownRef = useRef(null);

  const name = localStorage.getItem('username') || 'User';
  const role = localStorage.getItem('role') || 'Unknown Role';

  // Capitalize role display nicely
  const displayRole = role.charAt(0).toUpperCase() + role.slice(1);

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

  const handleLogout = () => {
    localStorage.clear();
    navigate('/login');
  };

  return (
    <nav className="bg-white shadow-sm border-b border-gray-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex justify-between h-16">
          <div className="flex items-center">
            <h1 className="text-xl font-bold text-gray-900 tracking-tight">{title || 'Portal'}</h1>
          </div>
          
          <div className="flex items-center relative" ref={dropdownRef}>
            <button 
              onClick={() => setDropdownOpen(!dropdownOpen)}
              className="flex items-center focus:outline-none focus:ring-2 focus:ring-blue-500 rounded-full p-1"
            >
              {/* Profile Avatar Icon */}
              <div className="h-9 w-9 rounded-full bg-blue-100 flex items-center justify-center text-blue-700 font-bold border border-blue-200">
                {name.charAt(0).toUpperCase()}
              </div>
            </button>

            {dropdownOpen && (
              <div className="origin-top-right absolute right-0 top-12 mt-2 w-56 rounded-md shadow-lg bg-white ring-1 ring-black ring-opacity-5 divide-y divide-gray-100 focus:outline-none z-50">
                <div className="px-4 py-3">
                  <p className="text-sm text-gray-900 truncate font-semibold">{name}</p>
                  <p className="text-sm font-medium text-gray-500 truncate">{displayRole}</p>
                </div>
                <div className="py-1">
                  <button
                    className="w-full text-left bg-white text-gray-700 block px-4 py-2 text-sm hover:bg-gray-50"
                  >
                    Change Password
                  </button>
                </div>
                <div className="py-1">
                  <button
                    onClick={handleLogout}
                    className="w-full text-left bg-white text-red-600 block px-4 py-2 text-sm hover:bg-red-50"
                  >
                    Logout
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </nav>
  );
};

export default Navbar;
