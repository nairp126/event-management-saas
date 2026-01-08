"""QR Code generation utility for tickets and check-ins."""

import logging
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers import RoundedModuleDrawer, CircleModuleDrawer, SquareModuleDrawer
# from qrcode.image.styles.colorfills import SolidFillColorMask, RadialGradientColorMask
from PIL import Image, ImageDraw, ImageFont
import io
import base64
from typing import Dict, Any, Optional, BinaryIO
import os

logger = logging.getLogger(__name__)

class QRCodeGenerator:
    """Utility class for generating QR codes."""
    
    def __init__(self):
        self.default_size = 10
        self.default_border = 4
        self.default_box_size = 10
        
    def generate_basic_qr(
        self,
        data: str,
        size: int = None,
        border: int = None,
        error_correction: str = "M"
    ) -> Image.Image:
        """Generate basic QR code image."""
        try:
            # Error correction levels
            error_levels = {
                "L": qrcode.constants.ERROR_CORRECT_L,  # ~7%
                "M": qrcode.constants.ERROR_CORRECT_M,  # ~15%
                "Q": qrcode.constants.ERROR_CORRECT_Q,  # ~25%
                "H": qrcode.constants.ERROR_CORRECT_H   # ~30%
            }
            
            qr = qrcode.QRCode(
                version=1,
                error_correction=error_levels.get(error_correction, qrcode.constants.ERROR_CORRECT_M),
                box_size=size or self.default_box_size,
                border=border or self.default_border,
            )
            
            qr.add_data(data)
            qr.make(fit=True)
            
            # Create QR code image
            qr_image = qr.make_image(fill_color="black", back_color="white")
            
            return qr_image
            
        except Exception as e:
            logger.error(f"Error generating basic QR code: {e}")
            raise
    
    def generate_styled_qr(
        self,
        data: str,
        style: str = "rounded",
        colors: Dict[str, str] = None,
        size: int = None,
        border: int = None,
        error_correction: str = "M"
    ) -> Image.Image:
        """Generate styled QR code with custom appearance."""
        try:
            error_levels = {
                "L": qrcode.constants.ERROR_CORRECT_L,
                "M": qrcode.constants.ERROR_CORRECT_M,
                "Q": qrcode.constants.ERROR_CORRECT_Q,
                "H": qrcode.constants.ERROR_CORRECT_H
            }
            
            qr = qrcode.QRCode(
                version=1,
                error_correction=error_levels.get(error_correction, qrcode.constants.ERROR_CORRECT_M),
                box_size=size or self.default_box_size,
                border=border or self.default_border,
            )
            
            qr.add_data(data)
            qr.make(fit=True)
            
            # Define styles
            module_drawers = {
                "square": SquareModuleDrawer(),
                "rounded": RoundedModuleDrawer(),
                "circle": CircleModuleDrawer()
            }
            
            # Default colors
            default_colors = {
                "fill_color": "black",
                "back_color": "white"
            }
            
            if colors:
                default_colors.update(colors)
            
            # Create styled image
            module_drawer = module_drawers.get(style, RoundedModuleDrawer())
            
            # Use solid colors (gradient functionality removed due to missing dependency)
            qr_image = qr.make_image(
                image_factory=StyledPilImage,
                module_drawer=module_drawer,
                fill_color=default_colors["fill_color"],
                back_color=default_colors["back_color"]
            )
            
            return qr_image
            
        except Exception as e:
            logger.error(f"Error generating styled QR code: {e}")
            raise
    
    def generate_ticket_qr(
        self,
        ticket_data: Dict[str, Any],
        event_info: Dict[str, Any] = None,
        style: str = "rounded",
        include_logo: bool = False,
        logo_path: str = None
    ) -> Image.Image:
        """Generate QR code specifically for event tickets."""
        try:
            # Create QR data string
            qr_data = ticket_data.get("security_hash", "")
            
            # Generate styled QR code
            qr_colors = {
                "fill_color": "#2563EB",  # Blue
                "back_color": "white"
            }
            
            qr_image = self.generate_styled_qr(
                data=qr_data,
                style=style,
                colors=qr_colors,
                size=12,
                border=2,
                error_correction="H"  # High error correction for logos
            )
            
            # Add logo if requested and available
            if include_logo and logo_path and os.path.exists(logo_path):
                qr_image = self._add_logo_to_qr(qr_image, logo_path)
            
            # Add border and ticket info
            if event_info:
                qr_image = self._add_ticket_border(qr_image, ticket_data, event_info)
            
            return qr_image
            
        except Exception as e:
            logger.error(f"Error generating ticket QR code: {e}")
            raise
    
    def _add_logo_to_qr(self, qr_image: Image.Image, logo_path: str) -> Image.Image:
        """Add logo to center of QR code."""
        try:
            # Open and resize logo
            logo = Image.open(logo_path)
            
            # Calculate logo size (should be ~10% of QR code size)
            qr_width, qr_height = qr_image.size
            logo_size = min(qr_width, qr_height) // 8
            
            # Resize logo
            logo = logo.resize((logo_size, logo_size), Image.Resampling.LANCZOS)
            
            # Create a white background for logo (for transparency)
            logo_bg = Image.new('RGB', (logo_size + 20, logo_size + 20), 'white')
            logo_bg.paste(logo, (10, 10))
            
            # Calculate position to center logo
            pos = (
                (qr_width - logo_bg.size[0]) // 2,
                (qr_height - logo_bg.size[1]) // 2
            )
            
            # Paste logo onto QR code
            qr_image.paste(logo_bg, pos)
            
            return qr_image
            
        except Exception as e:
            logger.warning(f"Failed to add logo to QR code: {e}")
            return qr_image
    
    def _add_ticket_border(
        self, 
        qr_image: Image.Image, 
        ticket_data: Dict[str, Any], 
        event_info: Dict[str, Any]
    ) -> Image.Image:
        """Add decorative border with ticket information."""
        try:
            # Create new image with border
            border_size = 50
            new_width = qr_image.width + (border_size * 2)
            new_height = qr_image.height + (border_size * 2) + 60  # Extra space for text
            
            # Create new image with white background
            bordered_image = Image.new('RGB', (new_width, new_height), 'white')
            
            # Paste QR code in center
            qr_pos = (border_size, border_size)
            bordered_image.paste(qr_image, qr_pos)
            
            # Add text information
            draw = ImageDraw.Draw(bordered_image)
            
            # Try to use a nice font, fallback to default
            try:
                title_font = ImageFont.truetype("arial.ttf", 16)
                info_font = ImageFont.truetype("arial.ttf", 12)
            except:
                title_font = ImageFont.load_default()
                info_font = ImageFont.load_default()
            
            # Add event title
            event_title = event_info.get("title", "Event Ticket")[:30]  # Truncate if too long
            text_y = qr_image.height + border_size + 10
            
            # Center the text
            text_bbox = draw.textbbox((0, 0), event_title, font=title_font)
            text_width = text_bbox[2] - text_bbox[0]
            text_x = (new_width - text_width) // 2
            
            draw.text((text_x, text_y), event_title, fill='black', font=title_font)
            
            # Add ticket number
            ticket_number = ticket_data.get("ticket_number", "")
            if ticket_number:
                ticket_text = f"Ticket: {ticket_number}"
                text_bbox = draw.textbbox((0, 0), ticket_text, font=info_font)
                text_width = text_bbox[2] - text_bbox[0]
                text_x = (new_width - text_width) // 2
                draw.text((text_x, text_y + 25), ticket_text, fill='gray', font=info_font)
            
            return bordered_image
            
        except Exception as e:
            logger.warning(f"Failed to add border to QR code: {e}")
            return qr_image
    
    def qr_to_base64(self, qr_image: Image.Image, format: str = "PNG") -> str:
        """Convert QR code image to base64 string."""
        try:
            buffer = io.BytesIO()
            qr_image.save(buffer, format=format)
            
            # Get base64 string
            base64_string = base64.b64encode(buffer.getvalue()).decode()
            
            # Return with data URI prefix
            return f"data:image/{format.lower()};base64,{base64_string}"
            
        except Exception as e:
            logger.error(f"Error converting QR code to base64: {e}")
            raise
    
    def qr_to_bytes(self, qr_image: Image.Image, format: str = "PNG") -> bytes:
        """Convert QR code image to bytes."""
        try:
            buffer = io.BytesIO()
            qr_image.save(buffer, format=format)
            return buffer.getvalue()
            
        except Exception as e:
            logger.error(f"Error converting QR code to bytes: {e}")
            raise
    
    def save_qr_to_file(self, qr_image: Image.Image, file_path: str) -> bool:
        """Save QR code image to file."""
        try:
            qr_image.save(file_path)
            return True
            
        except Exception as e:
            logger.error(f"Error saving QR code to file: {e}")
            return False
    
    def generate_batch_qr_codes(
        self,
        data_list: list,
        style: str = "rounded",
        output_format: str = "base64"
    ) -> list:
        """Generate multiple QR codes in batch."""
        try:
            qr_codes = []
            
            for data in data_list:
                try:
                    if isinstance(data, dict):
                        qr_data = data.get("data", "")
                        qr_style = data.get("style", style)
                    else:
                        qr_data = str(data)
                        qr_style = style
                    
                    # Generate QR code
                    qr_image = self.generate_styled_qr(qr_data, style=qr_style)
                    
                    # Convert to requested format
                    if output_format == "base64":
                        qr_result = self.qr_to_base64(qr_image)
                    elif output_format == "bytes":
                        qr_result = self.qr_to_bytes(qr_image)
                    else:
                        qr_result = qr_image
                    
                    qr_codes.append({
                        "data": qr_data,
                        "qr_code": qr_result,
                        "success": True
                    })
                    
                except Exception as e:
                    logger.error(f"Error generating QR code for data {data}: {e}")
                    qr_codes.append({
                        "data": data,
                        "qr_code": None,
                        "success": False,
                        "error": str(e)
                    })
            
            return qr_codes
            
        except Exception as e:
            logger.error(f"Error in batch QR generation: {e}")
            raise
    
    def validate_qr_data(self, data: str) -> Dict[str, Any]:
        """Validate QR code data before generation."""
        try:
            result = {
                "valid": True,
                "warnings": [],
                "recommendations": []
            }
            
            # Check data length
            if len(data) > 2953:  # Max capacity for QR code
                result["valid"] = False
                result["warnings"].append("Data too long for QR code")
            elif len(data) > 1000:
                result["warnings"].append("Large data size may result in dense QR code")
                result["recommendations"].append("Consider using shorter identifiers")
            
            # Check for special characters that might cause issues
            problematic_chars = ['\x00', '\x01', '\x02', '\x03']
            if any(char in data for char in problematic_chars):
                result["warnings"].append("Data contains control characters")
                result["recommendations"].append("Remove or encode control characters")
            
            # Check if data is empty
            if not data.strip():
                result["valid"] = False
                result["warnings"].append("Empty data provided")
            
            return result
            
        except Exception as e:
            logger.error(f"Error validating QR data: {e}")
            return {
                "valid": False,
                "warnings": [f"Validation error: {str(e)}"],
                "recommendations": []
            }
    
    def get_qr_info(self, qr_image: Image.Image) -> Dict[str, Any]:
        """Get information about generated QR code."""
        try:
            return {
                "width": qr_image.width,
                "height": qr_image.height,
                "format": qr_image.format or "PIL",
                "mode": qr_image.mode,
                "size_bytes": len(self.qr_to_bytes(qr_image))
            }
            
        except Exception as e:
            logger.error(f"Error getting QR code info: {e}")
            return {}
    
    def create_verification_qr(
        self,
        verification_url: str,
        event_title: str = None,
        attendee_name: str = None
    ) -> Image.Image:
        """Create QR code for verification/check-in purposes."""
        try:
            # Generate QR with verification URL
            qr_image = self.generate_styled_qr(
                data=verification_url,
                style="rounded",
                colors={"fill_color": "#059669", "back_color": "white"},  # Green theme
                size=10,
                border=2,
                error_correction="M"
            )
            
            # Add verification context if provided
            if event_title or attendee_name:
                qr_image = self._add_verification_context(qr_image, event_title, attendee_name)
            
            return qr_image
            
        except Exception as e:
            logger.error(f"Error creating verification QR code: {e}")
            raise
    
    def _add_verification_context(
        self,
        qr_image: Image.Image,
        event_title: str = None,
        attendee_name: str = None
    ) -> Image.Image:
        """Add context information to verification QR code."""
        try:
            # Create new image with space for text
            padding = 40
            text_height = 60
            new_width = qr_image.width + (padding * 2)
            new_height = qr_image.height + (padding * 2) + text_height
            
            # Create new image
            context_image = Image.new('RGB', (new_width, new_height), 'white')
            
            # Paste QR code
            qr_pos = (padding, padding)
            context_image.paste(qr_image, qr_pos)
            
            # Add context text
            draw = ImageDraw.Draw(context_image)
            
            try:
                font = ImageFont.truetype("arial.ttf", 14)
            except:
                font = ImageFont.load_default()
            
            text_y = qr_image.height + padding + 10
            
            # Add verification instruction
            instruction_text = "Scan to verify attendance"
            text_bbox = draw.textbbox((0, 0), instruction_text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_x = (new_width - text_width) // 2
            draw.text((text_x, text_y), instruction_text, fill='#059669', font=font)
            
            # Add event/attendee info if provided
            if event_title:
                event_text = f"Event: {event_title[:25]}{'...' if len(event_title) > 25 else ''}"
                text_bbox = draw.textbbox((0, 0), event_text, font=font)
                text_width = text_bbox[2] - text_bbox[0]
                text_x = (new_width - text_width) // 2
                draw.text((text_x, text_y + 20), event_text, fill='black', font=font)
            
            if attendee_name:
                name_text = f"Attendee: {attendee_name}"
                text_bbox = draw.textbbox((0, 0), name_text, font=font)
                text_width = text_bbox[2] - text_bbox[0]
                text_x = (new_width - text_width) // 2
                draw.text((text_x, text_y + 40), name_text, fill='gray', font=font)
            
            return context_image
            
        except Exception as e:
            logger.warning(f"Failed to add verification context: {e}")
            return qr_image