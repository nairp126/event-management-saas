// src/components/dashboard/DashboardChart.tsx
import React from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { TrendData } from "@/types";
import { formatNumber } from "@/utils/format";

interface DashboardChartProps {
  data: TrendData[];
}

export const DashboardChart: React.FC<DashboardChartProps> = ({ data }) => {
  if (!data || data.length === 0) {
    return (
      <div className="h-64 flex items-center justify-center text-gray-500">
        No data available
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={data}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          dataKey="date"
          tickFormatter={(value) => new Date(value).toLocaleDateString()}
        />
        <YAxis tickFormatter={formatNumber} />
        <Tooltip
          labelFormatter={(value) => new Date(value).toLocaleDateString()}
          formatter={(value: number, name: string) => [
            formatNumber(value),
            name,
          ]}
        />
        <Line
          type="monotone"
          dataKey="registrations"
          stroke="#3b82f6"
          strokeWidth={2}
          name="Registrations"
        />
        <Line
          type="monotone"
          dataKey="check_ins"
          stroke="#10b981"
          strokeWidth={2}
          name="Check-ins"
        />
      </LineChart>
    </ResponsiveContainer>
  );
};

