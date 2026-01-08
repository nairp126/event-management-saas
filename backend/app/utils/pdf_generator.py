"""PDF generation utility for tickets, reports, and certificates."""

import logging
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics import renderPDF
from PIL import Image
import io
from datetime import datetime
from typing import Dict, Any, List, BinaryIO, Optional

from .qr_generator import QRCodeGenerator

logger = logging.getLogger(__name__)

class PDFGenerator:
    """Utility class for generating PDF documents."""
    
    def __init__(self):
        self.qr_generator = QRCodeGenerator()
        self.styles = getSampleStyleSheet()
        
        # Create custom styles
        self.title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Title'],
            fontSize=24,
            spaceAfter=30,
            textColor=colors.darkblue
        )
        
        self.subtitle_style = ParagraphStyle(
            'CustomSubtitle',
            parent=self.styles['Heading2'],
            fontSize=16,
            spaceAfter=20,
            textColor=colors.blue
        )
        
        self.body_style = ParagraphStyle(
            'CustomBody',
            parent=self.styles['Normal'],
            fontSize=12,
            spaceAfter=12
        )
    
    def generate_ticket_pdf(
        self,
        ticket_data: Dict[str, Any],
        event_data: Dict[str, Any],
        attendee_data: Dict[str, Any],
        organization_data: Dict[str, Any] = None,
        template_config: Dict[str, Any] = None
    ) -> bytes:
        """Generate PDF ticket with QR code."""
        try:
            buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=letter,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=18
            )
            
            # Build content
            content = []
            
            # Header with organization logo if available
            if organization_data and organization_data.get('logo_url'):
                content.append(self._add_organization_header(organization_data))
                content.append(Spacer(1, 20))
            
            # Ticket title
            title = f"Event Ticket"
            content.append(Paragraph(title, self.title_style))
            
            # Event information
            event_title = event_data.get('title', 'Event')
            content.append(Paragraph(f"<b>{event_title}</b>", self.subtitle_style))
            
            # Event details table
            event_details = [
                ['Date:', event_data.get('start_datetime', '').strftime('%B %d, %Y') if event_data.get('start_datetime') else 'TBD'],
                ['Time:', event_data.get('start_datetime', '').strftime('%I:%M %p') if event_data.get('start_datetime') else 'TBD'],
                ['Location:', event_data.get('location', 'TBD')],
                ['Ticket Type:', ticket_data.get('ticket_type', 'General')],
                ['Ticket Number:', ticket_data.get('ticket_number', '')]
            ]
            
            event_table = Table(event_details, colWidths=[1.5*inch, 4*inch])
            event_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 12),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            
            content.append(event_table)
            content.append(Spacer(1, 30))
            
            # Attendee information
            content.append(Paragraph("<b>Attendee Information</b>", self.subtitle_style))
            
            attendee_details = [
                ['Name:', f"{attendee_data.get('first_name', '')} {attendee_data.get('last_name', '')}"],
                ['Email:', attendee_data.get('email', '')],
                ['Registration:', attendee_data.get('registration_status', 'Confirmed').title()]
            ]
            
            if attendee_data.get('organization'):
                attendee_details.append(['Organization:', attendee_data.get('organization')])
            
            attendee_table = Table(attendee_details, colWidths=[1.5*inch, 4*inch])
            attendee_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 12),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            
            content.append(attendee_table)
            content.append(Spacer(1, 30))
            
            # QR Code section
            content.append(Paragraph("<b>Check-in QR Code</b>", self.subtitle_style))
            content.append(Paragraph("Present this QR code at the event for quick check-in:", self.body_style))
            
            # Generate QR code
            qr_image = self.qr_generator.generate_ticket_qr(
                ticket_data=ticket_data,
                event_info=event_data,
                style="rounded"
            )
            
            # Convert QR code to reportlab image
            qr_buffer = io.BytesIO()
            qr_image.save(qr_buffer, format='PNG')
            qr_buffer.seek(0)
            
            qr_rl_image = RLImage(qr_buffer, width=2*inch, height=2*inch)
            content.append(qr_rl_image)
            content.append(Spacer(1, 20))
            
            # Footer with instructions
            instructions = [
                "• Please arrive 15 minutes before the event starts",
                "• Present this ticket and a valid ID at check-in",
                "• Keep this ticket for your records",
                "• Contact event organizers if you have any questions"
            ]
            
            for instruction in instructions:
                content.append(Paragraph(instruction, self.body_style))
            
            # Build PDF
            doc.build(content)
            
            # Get PDF bytes
            pdf_bytes = buffer.getvalue()
            buffer.close()
            
            return pdf_bytes
            
        except Exception as e:
            logger.error(f"Error generating ticket PDF: {e}")
            raise
    
    def generate_attendance_certificate(
        self,
        attendee_data: Dict[str, Any],
        event_data: Dict[str, Any],
        attendance_data: Dict[str, Any],
        organization_data: Dict[str, Any] = None
    ) -> bytes:
        """Generate attendance certificate PDF."""
        try:
            buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=50,
                leftMargin=50,
                topMargin=50,
                bottomMargin=50
            )
            
            content = []
            
            # Certificate border (simple rectangle)
            content.append(Spacer(1, 50))
            
            # Certificate title
            cert_title = "CERTIFICATE OF ATTENDANCE"
            title_style = ParagraphStyle(
                'CertTitle',
                parent=self.styles['Title'],
                fontSize=28,
                spaceAfter=40,
                alignment=1,  # Center
                textColor=colors.darkblue,
                fontName='Helvetica-Bold'
            )
            content.append(Paragraph(cert_title, title_style))
            
            # Awarded to
            awarded_style = ParagraphStyle(
                'Awarded',
                fontSize=16,
                spaceAfter=20,
                alignment=1,
                textColor=colors.black
            )
            content.append(Paragraph("This is to certify that", awarded_style))
            
            # Attendee name
            name_style = ParagraphStyle(
                'AttendeeName',
                fontSize=24,
                spaceAfter=30,
                alignment=1,
                textColor=colors.darkblue,
                fontName='Helvetica-Bold'
            )
            attendee_name = f"{attendee_data.get('first_name', '')} {attendee_data.get('last_name', '')}"
            content.append(Paragraph(attendee_name, name_style))
            
            # Event details
            event_style = ParagraphStyle(
                'EventDetails',
                fontSize=16,
                spaceAfter=15,
                alignment=1,
                textColor=colors.black
            )
            
            content.append(Paragraph("has successfully attended", event_style))
            
            event_title_style = ParagraphStyle(
                'EventTitle',
                fontSize=20,
                spaceAfter=20,
                alignment=1,
                textColor=colors.darkblue,
                fontName='Helvetica-Bold'
            )
            content.append(Paragraph(event_data.get('title', 'Event'), event_title_style))
            
            # Event date and duration
            event_date = event_data.get('start_datetime', '')
            if event_date:
                date_text = f"held on {event_date.strftime('%B %d, %Y')}"
                content.append(Paragraph(date_text, event_style))
            
            # Duration if available
            if attendance_data.get('duration_minutes'):
                duration_hours = attendance_data['duration_minutes'] / 60
                duration_text = f"Duration: {duration_hours:.1f} hours"
                content.append(Paragraph(duration_text, event_style))
            
            content.append(Spacer(1, 40))
            
            # Certificate footer
            footer_style = ParagraphStyle(
                'Footer',
                fontSize=12,
                spaceAfter=10,
                alignment=1,
                textColor=colors.gray
            )
            
            # Date issued
            issue_date = datetime.now().strftime('%B %d, %Y')
            content.append(Paragraph(f"Certificate issued on {issue_date}", footer_style))
            
            # Organization name if available
            if organization_data:
                org_name = organization_data.get('name', '')
                content.append(Paragraph(f"Issued by {org_name}", footer_style))
            
            # Build PDF
            doc.build(content)
            
            pdf_bytes = buffer.getvalue()
            buffer.close()
            
            return pdf_bytes
            
        except Exception as e:
            logger.error(f"Error generating attendance certificate: {e}")
            raise
    
    def generate_event_report_pdf(
        self,
        event_data: Dict[str, Any],
        attendance_stats: Dict[str, Any],
        attendee_list: List[Dict[str, Any]] = None
    ) -> bytes:
        """Generate event report PDF."""
        try:
            buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=72
            )
            
            content = []
            
            # Report title
            title = f"Event Report: {event_data.get('title', 'Event')}"
            content.append(Paragraph(title, self.title_style))
            content.append(Spacer(1, 20))
            
            # Event summary
            content.append(Paragraph("Event Summary", self.subtitle_style))
            
            summary_data = [
                ['Event Title:', event_data.get('title', 'N/A')],
                ['Date:', event_data.get('start_datetime', '').strftime('%B %d, %Y at %I:%M %p') if event_data.get('start_datetime') else 'N/A'],
                ['Location:', event_data.get('location', 'N/A')],
                ['Type:', event_data.get('event_type', 'N/A')],
                ['Capacity:', str(event_data.get('capacity', 'Unlimited'))],
                ['Status:', event_data.get('status', 'N/A').title()]
            ]
            
            summary_table = Table(summary_data, colWidths=[2*inch, 4*inch])
            summary_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 11),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ]))
            
            content.append(summary_table)
            content.append(Spacer(1, 30))
            
            # Attendance statistics
            content.append(Paragraph("Attendance Statistics", self.subtitle_style))
            
            stats_data = [
                ['Total Registered:', str(attendance_stats.get('total_registered', 0))],
                ['Total Attended:', str(attendance_stats.get('total_checked_in', 0))],
                ['Currently Present:', str(attendance_stats.get('currently_present', 0))],
                ['No Shows:', str(attendance_stats.get('no_shows', 0))],
                ['Attendance Rate:', f"{attendance_stats.get('attendance_rate', 0)}%"]
            ]
            
            stats_table = Table(stats_data, colWidths=[2*inch, 2*inch])
            stats_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 11),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ('BACKGROUND', (0, 0), (0, -1), colors.lightblue),
            ]))
            
            content.append(stats_table)
            
            # Attendee list if provided
            if attendee_list:
                content.append(Spacer(1, 30))
                content.append(Paragraph("Attendee List", self.subtitle_style))
                
                # Create attendee table
                attendee_headers = ['Name', 'Email', 'Status', 'Check-in Time']
                attendee_data = [attendee_headers]
                
                for attendee in attendee_list[:50]:  # Limit to first 50 for PDF
                    row = [
                        f"{attendee.get('first_name', '')} {attendee.get('last_name', '')}",
                        attendee.get('email', ''),
                        attendee.get('attendance_status', 'Registered'),
                        attendee.get('checked_in_at', '').strftime('%m/%d %H:%M') if attendee.get('checked_in_at') else ''
                    ]
                    attendee_data.append(row)
                
                attendee_table = Table(attendee_data, colWidths=[1.5*inch, 2.5*inch, 1*inch, 1*inch])
                attendee_table.setStyle(TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
                ]))
                
                content.append(attendee_table)
                
                if len(attendee_list) > 50:
                    content.append(Spacer(1, 10))
                    content.append(Paragraph(f"... and {len(attendee_list) - 50} more attendees", self.body_style))
            
            # Footer
            content.append(Spacer(1, 30))
            footer_text = f"Report generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}"
            footer_style = ParagraphStyle(
                'Footer',
                fontSize=10,
                textColor=colors.gray,
                alignment=1
            )
            content.append(Paragraph(footer_text, footer_style))
            
            # Build PDF
            doc.build(content)
            
            pdf_bytes = buffer.getvalue()
            buffer.close()
            
            return pdf_bytes
            
        except Exception as e:
            logger.error(f"Error generating event report PDF: {e}")
            raise
    
    def _add_organization_header(self, organization_data: Dict[str, Any]) -> object:
        """Add organization header with logo to PDF."""
        try:
            # This would require downloading the logo from URL
            # For now, just return organization name as header
            org_name = organization_data.get('name', 'Organization')
            header_style = ParagraphStyle(
                'OrgHeader',
                fontSize=14,
                textColor=colors.blue,
                alignment=1
            )
            return Paragraph(org_name, header_style)
            
        except Exception as e:
            logger.warning(f"Could not add organization header: {e}")
            return Spacer(1, 0)
    
    def generate_bulk_tickets_pdf(
        self,
        tickets_data: List[Dict[str, Any]],
        event_data: Dict[str, Any]
    ) -> bytes:
        """Generate PDF with multiple tickets."""
        try:
            buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=36,
                leftMargin=36,
                topMargin=36,
                bottomMargin=36
            )
            
            content = []
            
            for i, ticket_info in enumerate(tickets_data):
                if i > 0:
                    # Add page break between tickets
                    content.append(Spacer(1, 50))
                
                # Individual ticket content
                ticket_content = self._generate_single_ticket_content(
                    ticket_info['ticket_data'],
                    event_data,
                    ticket_info['attendee_data']
                )
                content.extend(ticket_content)
            
            # Build PDF
            doc.build(content)
            
            pdf_bytes = buffer.getvalue()
            buffer.close()
            
            return pdf_bytes
            
        except Exception as e:
            logger.error(f"Error generating bulk tickets PDF: {e}")
            raise
    
    def _generate_single_ticket_content(
        self,
        ticket_data: Dict[str, Any],
        event_data: Dict[str, Any],
        attendee_data: Dict[str, Any]
    ) -> List:
        """Generate content for a single ticket (used in bulk generation)."""
        content = []
        
        # Simplified ticket layout for bulk generation
        ticket_title = f"Ticket: {ticket_data.get('ticket_number', '')}"
        content.append(Paragraph(ticket_title, self.subtitle_style))
        
        attendee_name = f"{attendee_data.get('first_name', '')} {attendee_data.get('last_name', '')}"
        content.append(Paragraph(f"Attendee: {attendee_name}", self.body_style))
        content.append(Paragraph(f"Event: {event_data.get('title', '')}", self.body_style))
        
        # Add QR code
        qr_image = self.qr_generator.generate_basic_qr(ticket_data.get('security_hash', ''))
        qr_buffer = io.BytesIO()
        qr_image.save(qr_buffer, format='PNG')
        qr_buffer.seek(0)
        
        qr_rl_image = RLImage(qr_buffer, width=1.5*inch, height=1.5*inch)
        content.append(qr_rl_image)
        
        return content