"""Unit tests for pfSense MCP Server client."""

import json
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import urlsplit

import aiohttp
import pytest

from src.exceptions import PfSenseConnectionError
from src.pfsense_client import HTTPPfSenseClient


class TestPfSenseClientMock:
    """Exercise the real async client against a fake HTTP session."""

    @pytest.fixture
    def client(self, mock_pfsense_config):
        config = {
            **mock_pfsense_config,
            "host": "192.0.2.1",
            "ssl_verify": "true",
            "retry_max_attempts": 1,
        }
        client = HTTPPfSenseClient(config)
        client.session = MagicMock(spec=aiohttp.ClientSession)
        return client

    @staticmethod
    def respond(client, *payloads):
        calls = []
        for payload in payloads:
            response = MagicMock(status=200)
            response.text = AsyncMock(return_value=json.dumps(payload))
            context = MagicMock()
            context.__aenter__ = AsyncMock(return_value=response)
            context.__aexit__ = AsyncMock(return_value=False)
            calls.append(context)
        client.session.request.side_effect = calls

    @pytest.mark.asyncio
    async def test_client_get_system_info(self, client):
        self.respond(client, {"data": {"version": "2.7.0"}}, {"data": {"ready": True}})
        result = await client.get_system_info()
        assert result["version"] == "2.7.0"
        assert result["status"] == {"ready": True}
        assert [urlsplit(call.kwargs["url"]).path for call in
                client.session.request.call_args_list] == [
            "/api/v2/system/version", "/api/v2/status/system",
        ]

    @pytest.mark.asyncio
    async def test_client_get_interfaces(self, client):
        self.respond(client, {"data": [{"name": "wan"}]}, {"data": [{"up": True}]})
        result = await client.get_interfaces()
        assert result["interfaces"] == [{"name": "wan"}]
        assert result["status"] == [{"up": True}]
        assert [urlsplit(call.kwargs["url"]).path for call in
                client.session.request.call_args_list] == [
            "/api/v2/interfaces", "/api/v2/status/interfaces",
        ]

    @pytest.mark.asyncio
    async def test_client_connection_error(self, client):
        client.session.request.side_effect = aiohttp.ClientConnectionError("Connection refused")
        with pytest.raises(PfSenseConnectionError, match="Connection refused"):
            await client.get_system_info()
        client.session.request.assert_called_once()


class TestFirewallRuleValidation:
    """Test firewall rule validation."""
    
    def test_valid_firewall_rule(self, sample_firewall_rule):
        """Test that valid firewall rules pass validation."""
        from src.utils.validation import validate_id, validate_port, validate_ip_address
        
        # Test individual components
        assert validate_port(sample_firewall_rule["port"]) is True
        assert sample_firewall_rule["action"] in ["pass", "block", "reject"]
        assert sample_firewall_rule["protocol"] in ["tcp", "udp", "icmp", "any"]
    
    def test_invalid_port(self):
        """Test invalid port validation."""
        from src.utils.validation import validate_port
        
        assert validate_port(0) is False
        assert validate_port(65536) is False
        assert validate_port(-1) is False
    
    def test_valid_ip_addresses(self):
        """Test IP address validation."""
        from src.utils.validation import validate_ip_address
        
        assert validate_ip_address("192.168.1.1") is True
        assert validate_ip_address("10.0.0.0") is True
        assert validate_ip_address("::1") is True
    
    def test_invalid_ip_addresses(self):
        """Test invalid IP addresses."""
        from src.utils.validation import validate_ip_address
        
        assert validate_ip_address("256.256.256.256") is False
        assert validate_ip_address("not-an-ip") is False
        assert validate_ip_address("") is False


class TestServiceManagement:
    """Test service management validation."""
    
    def test_valid_service_names(self):
        """Test valid service names."""
        from src.utils.validation import validate_service_name
        
        valid_services = ["openvpn", "ipsec", "wireguard", "haproxy"]
        for service in valid_services:
            assert validate_service_name(service) is True
    
    def test_invalid_service_names(self):
        """Test invalid service names with injection attempts."""
        from src.utils.validation import validate_service_name
        
        invalid_services = [
            "",
            "service; rm -rf /",
            "service && reboot",
            "../../../etc/init.d/evil"
        ]
        for service in invalid_services:
            assert validate_service_name(service) is False
