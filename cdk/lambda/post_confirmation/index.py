import json
import os
import urllib.request
import urllib.error
import logging
import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Cache values to avoid repeated API calls during Lambda warm starts
_cached_internal_key = None
_cached_alb_dns = None

def get_internal_api_key():
    """Fetch INTERNAL_API_KEY from Secrets Manager (cached)."""
    global _cached_internal_key
    if _cached_internal_key:
        return _cached_internal_key
    
    secret_arn = os.environ.get('INTERNAL_API_KEY_SECRET_ARN')
    if not secret_arn:
        raise Exception("INTERNAL_API_KEY_SECRET_ARN not set")
    
    client = boto3.client('secretsmanager')
    response = client.get_secret_value(SecretId=secret_arn)
    _cached_internal_key = response['SecretString']
    return _cached_internal_key

def get_alb_dns():
    """Fetch ALB DNS from SSM Parameter Store (cached)."""
    global _cached_alb_dns
    if _cached_alb_dns:
        return _cached_alb_dns
    
    ssm_path = os.environ.get('ALB_DNS_SSM_PATH')
    if not ssm_path:
        raise Exception("ALB_DNS_SSM_PATH not set")
    
    region = os.environ.get('AWS_REGION_OVERRIDE') or os.environ.get('AWS_REGION')
    client = boto3.client('ssm', region_name=region)
    response = client.get_parameter(Name=ssm_path)
    _cached_alb_dns = response['Parameter']['Value']
    return _cached_alb_dns

def handler(event, context):
    """
    Cognito Post Confirmation Lambda Trigger.
    Provisions a tenant/organization for the new user via internal API.
    """
    logger.info("Received event: " + json.dumps(event))

    # Only run on ConfirmSignUp (not ForgotPassword etc)
    if event['triggerSource'] != 'PostConfirmation_ConfirmSignUp':
        logger.info(f"Skipping trigger source: {event['triggerSource']}")
        return event

    try:
        user_attributes = event['request']['userAttributes']
        user_id = user_attributes.get('sub')
        email = user_attributes.get('email')
        
        # Fallbacks for names
        given_name = user_attributes.get('given_name', 'User')
        family_name = user_attributes.get('family_name', '')

        if not email:
            logger.error("No email found in user attributes")
            return event

        # Construct Payload
        payload = {
            "user_id": user_id,
            "email": email,
            "first_name": given_name,
            "last_name": family_name
        }
        
        # Fetch config from AWS services
        api_domain = get_alb_dns()
        internal_key = get_internal_api_key()
        protocol = os.environ.get('PROTOCOL', 'http')
            
        url = f"{protocol}://{api_domain}/api/v1/internal/provision-tenant"
        
        data = json.dumps(payload).encode('utf-8')
        
        req = urllib.request.Request(url, data=data, method='POST')
        req.add_header('Content-Type', 'application/json')
        req.add_header('X-Internal-Token', internal_key)
        
        logger.info(f"Calling Internal API: {url} for user {email}")
        
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                resp_body = response.read().decode('utf-8')
                status_code = response.getcode()
                logger.info(f"API Response ({status_code}): {resp_body}")
                
        except urllib.error.HTTPError as e:
            logger.error(f"HTTP Error: {e.code} - {e.read().decode('utf-8')}")
            raise e
        except urllib.error.URLError as e:
            logger.error(f"URL Error: {e.reason}")
            raise e
            
    except Exception as e:
        logger.error(f"Error provisioning tenant: {e}", exc_info=True)
        # Reraise to signal failure to Cognito
        raise e

    return event
