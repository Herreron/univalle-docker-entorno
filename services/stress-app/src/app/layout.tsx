import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'Univalle StressLab — Simulador E-Commerce bajo Estrés',
  description:
    'Aplicación generadora de carga controlada sobre CPU, Event Loop y PostgreSQL para Sistemas Operativos — Universidad del Valle Sede Tuluá.',
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="es">
      <body>{children}</body>
    </html>
  );
}
