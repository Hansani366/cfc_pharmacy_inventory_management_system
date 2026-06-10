import { Routes, Route, Navigate } from 'react-router-dom';

import ProtectedRoute from './auth/ProtectedRoute.jsx';
import Layout from './components/Layout.jsx';

import Login from './pages/Login.jsx';
import Dashboard from './pages/Dashboard.jsx';
import Medicines from './pages/Medicines.jsx';
import Categories from './pages/Categories.jsx';
import Suppliers from './pages/Suppliers.jsx';
import Branches from './pages/Branches.jsx';
import Users from './pages/Users.jsx';
import Stock from './pages/Stock.jsx';
import StockIn from './pages/StockIn.jsx';
import StockOut from './pages/StockOut.jsx';
import Transfers from './pages/Transfers.jsx';
import Expiring from './pages/Expiring.jsx';
import LowStock from './pages/LowStock.jsx';
import Feedback from './pages/Feedback.jsx';
import Prescriptions from './pages/Prescriptions.jsx';
import Orders from './pages/Orders.jsx';
import Customers from './pages/Customers.jsx';

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="medicines" element={<Medicines />} />
        <Route path="categories" element={<Categories />} />
        <Route path="suppliers" element={<Suppliers />} />
        <Route
          path="branches"
          element={
            <ProtectedRoute adminOnly>
              <Branches />
            </ProtectedRoute>
          }
        />
        <Route
          path="users"
          element={
            <ProtectedRoute adminOnly>
              <Users />
            </ProtectedRoute>
          }
        />
        <Route path="stock" element={<Stock />} />
        <Route path="stock-in" element={<StockIn />} />
        <Route path="stock-out" element={<StockOut />} />
        <Route path="transfers" element={<Transfers />} />
        <Route path="expiring" element={<Expiring />} />
        <Route path="low-stock" element={<LowStock />} />
        <Route path="prescriptions" element={<Prescriptions />} />
        <Route path="orders" element={<Orders />} />
        <Route
          path="customers"
          element={
            <ProtectedRoute adminOnly>
              <Customers />
            </ProtectedRoute>
          }
        />
        <Route
          path="feedback"
          element={
            <ProtectedRoute adminOnly>
              <Feedback />
            </ProtectedRoute>
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
