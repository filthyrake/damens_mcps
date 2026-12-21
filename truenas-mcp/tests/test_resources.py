"""Unit tests for TrueNAS MCP Server resource methods."""

import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, create_autospec

from src.truenas_client import TrueNASClient


@pytest.fixture
def mock_client():
    return create_autospec(TrueNASClient, instance=True, spec_set=True)


@pytest.fixture
def mock_truenas_api_responses():
    return {
        "pools": [{"name": "tank"}, {"name": "backup"}],
        "datasets": [{"name": "tank/media"}, {"name": "tank/backups"}],
        "interfaces": [
            {"name": "em0", "state": {"link_state": "LINK_STATE_UP"}},
            {"name": "em1", "state": {"link_state": "LINK_STATE_DOWN"}},
        ],
        "services": [
            {"service": "ssh", "state": "RUNNING"},
            {"service": "nfs", "state": "STOPPED"},
        ],
    }


@pytest.fixture
def sample_pool_config():
    return {"name": "test-pool", "disks": ["test-disk0", "test-disk1"], "raid_type": "mirror"}


@pytest.fixture
def sample_dataset_config():
    return {"name": "test-dataset", "pool": "test-pool", "type": "FILESYSTEM"}


async def call_resource(resource, name, arguments=None):
    result = await resource.handle_tool(SimpleNamespace(name=name, arguments=arguments or {}))
    assert result.is_error is False, result.content
    assert len(result.content) == 1
    assert result.content[0].type == "text"
    return result.content[0].text


class TestStorageResource:
    """Test storage resource methods."""
    
    @pytest.mark.asyncio
    async def test_get_pools(self, mock_client, mock_truenas_api_responses):
        """Test getting storage pools."""
        from src.resources.storage import StorageResource
        
        mock_client.get_pools = AsyncMock(return_value=mock_truenas_api_responses["pools"])
        resource = StorageResource(mock_client)
        
        result = await call_resource(resource, "truenas_storage_get_pools")
        assert result == "[0]:\n  name: tank\n[1]:\n  name: backup"
        mock_client.get_pools.assert_awaited_once_with()
    
    @pytest.mark.asyncio
    async def test_get_datasets(self, mock_client, mock_truenas_api_responses):
        """Test getting datasets."""
        from src.resources.storage import StorageResource
        
        mock_client.get_datasets = AsyncMock(return_value=mock_truenas_api_responses["datasets"])
        resource = StorageResource(mock_client)
        
        result = await call_resource(resource, "truenas_storage_get_datasets", {"pool_id": "tank"})
        assert result == "[0]:\n  name: tank/media\n[1]:\n  name: tank/backups"
        mock_client.get_datasets.assert_awaited_once_with("tank")
    
    @pytest.mark.asyncio
    async def test_create_pool(self, mock_client, sample_pool_config):
        """Test creating a storage pool."""
        from src.resources.storage import StorageResource
        
        mock_client.create_pool = AsyncMock(return_value={"status": "success"})
        resource = StorageResource(mock_client)
        
        result = await call_resource(resource, "truenas_storage_create_pool", sample_pool_config)
        assert result == "status: success"
        mock_client.create_pool.assert_awaited_once_with(sample_pool_config)


class TestNetworkResource:
    """Test network resource methods."""
    
    @pytest.mark.asyncio
    async def test_get_interfaces(self, mock_client, mock_truenas_api_responses):
        """Test getting network interfaces."""
        from src.resources.network import NetworkResource
        
        mock_client.get_interfaces = AsyncMock(return_value=mock_truenas_api_responses["interfaces"])
        resource = NetworkResource(mock_client)
        
        result = await call_resource(resource, "truenas_network_get_interfaces")
        assert [line.strip() for line in result.splitlines() if "name:" in line] == ["name: em0", "name: em1"]
        mock_client.get_interfaces.assert_awaited_once_with()
    
    @pytest.mark.asyncio
    async def test_interface_state(self, mock_client, mock_truenas_api_responses):
        """Test checking interface state."""
        from src.resources.network import NetworkResource
        
        mock_client.get_interfaces = AsyncMock(return_value=mock_truenas_api_responses["interfaces"])
        resource = NetworkResource(mock_client)
        
        interfaces = await call_resource(resource, "truenas_network_get_interfaces")
        assert interfaces == (
            "[0]:\n  name: em0\n  state:\n    link_state: LINK_STATE_UP\n"
            "[1]:\n  name: em1\n  state:\n    link_state: LINK_STATE_DOWN"
        )
        mock_client.get_interfaces.assert_awaited_once_with()


class TestServicesResource:
    """Test services resource methods."""
    
    @pytest.mark.asyncio
    async def test_get_services(self, mock_client, mock_truenas_api_responses):
        """Test getting services."""
        from src.resources.services import ServicesResource
        
        mock_client.get_services = AsyncMock(return_value=mock_truenas_api_responses["services"])
        resource = ServicesResource(mock_client)
        
        result = await call_resource(resource, "truenas_services_get_all")
        assert [line.strip() for line in result.splitlines() if "service:" in line] == ["service: ssh", "service: nfs"]
        mock_client.get_services.assert_awaited_once_with()
    
    @pytest.mark.asyncio
    async def test_service_state(self, mock_client, mock_truenas_api_responses):
        """Test checking service state."""
        from src.resources.services import ServicesResource
        
        mock_client.get_services = AsyncMock(return_value=mock_truenas_api_responses["services"])
        resource = ServicesResource(mock_client)
        
        services = await call_resource(resource, "truenas_services_get_all")
        assert services == "[0]:\n  service: ssh\n  state: RUNNING\n[1]:\n  service: nfs\n  state: STOPPED"
        mock_client.get_services.assert_awaited_once_with()
    
    @pytest.mark.asyncio
    async def test_start_service(self, mock_client):
        """Test starting a service."""
        from src.resources.services import ServicesResource
        
        mock_client.start_service = AsyncMock(return_value={"status": "started"})
        resource = ServicesResource(mock_client)
        
        result = await call_resource(resource, "truenas_services_start_service", {"service_id": "nfs"})
        assert result == "status: started"
        mock_client.start_service.assert_awaited_once_with("nfs")
    
    @pytest.mark.asyncio
    async def test_stop_service(self, mock_client):
        """Test stopping a service."""
        from src.resources.services import ServicesResource
        
        mock_client.stop_service = AsyncMock(return_value={"status": "stopped"})
        resource = ServicesResource(mock_client)
        
        result = await call_resource(resource, "truenas_services_stop_service", {"service_id": "ssh"})
        assert result == "status: stopped"
        mock_client.stop_service.assert_awaited_once_with("ssh")


class TestSystemResource:
    """Test system resource methods."""
    
    @pytest.mark.asyncio
    async def test_get_system_info(self, mock_client):
        """Test getting system information."""
        from src.resources.system import SystemResource
        
        mock_client.get_system_info = AsyncMock(return_value={
            "hostname": "truenas-test",
            "version": "TrueNAS-SCALE-22.12.0"
        })
        resource = SystemResource(mock_client)
        
        result = await call_resource(resource, "truenas_system_get_info")
        assert result == "hostname: truenas-test\nversion: TrueNAS-SCALE-22.12.0"
        mock_client.get_system_info.assert_awaited_once_with()
    
    @pytest.mark.asyncio
    async def test_get_version(self, mock_client):
        """Test getting TrueNAS version."""
        from src.resources.system import SystemResource
        
        mock_client.get_version = AsyncMock(return_value="TrueNAS-SCALE-22.12.0")
        resource = SystemResource(mock_client)
        
        result = await call_resource(resource, "truenas_system_get_version")
        assert result == "TrueNAS-SCALE-22.12.0"
        mock_client.get_version.assert_awaited_once_with()


class TestUsersResource:
    """Test users resource methods."""
    
    @pytest.mark.asyncio
    async def test_get_users(self, mock_client):
        """Test getting users."""
        from src.resources.users import UsersResource
        
        mock_client.get_users = AsyncMock(return_value=[
            {"username": "root", "uid": 0},
            {"username": "testuser", "uid": 1001}
        ])
        resource = UsersResource(mock_client)
        
        result = await call_resource(resource, "truenas_users_get_all")
        assert result == "[0]:\n  username: root\n  uid: 0\n[1]:\n  username: testuser\n  uid: 1001"
        mock_client.get_users.assert_awaited_once_with()
    
    @pytest.mark.asyncio
    async def test_create_user(self, mock_client):
        """Test creating a user."""
        from src.resources.users import UsersResource
        
        user_config = {
            "username": "newuser",
            "full_name": "New User",
            "password": "test-only-not-a-device-password"
        }
        
        mock_client.create_user = AsyncMock(return_value={"id": 1002})
        resource = UsersResource(mock_client)
        
        result = await call_resource(resource, "truenas_users_create_user", user_config)
        assert result == "id: 1002"
        mock_client.create_user.assert_awaited_once_with(user_config)


class TestValidation:
    """Test validation for TrueNAS configurations."""
    
    def test_validate_pool_config(self, sample_pool_config):
        """Test pool configuration validation."""
        from src.utils.validation import validate_pool_config
        
        result = validate_pool_config(sample_pool_config)
        assert result is True
    
    def test_invalid_pool_config_empty_disks(self):
        """Test pool configuration with no disks."""
        from src.utils.validation import validate_pool_config
        
        invalid_config = {
            "name": "test-pool",
            "disks": [],  # Empty disks list
            "raid_type": "mirror"
        }
        
        result = validate_pool_config(invalid_config)
        assert result is False
    
    def test_validate_dataset_config(self, sample_dataset_config):
        """Test dataset configuration validation."""
        from src.utils.validation import validate_dataset_config
        
        result = validate_dataset_config(sample_dataset_config)
        assert result is True
    
    def test_invalid_dataset_type(self):
        """Test dataset configuration with invalid type."""
        from src.utils.validation import validate_dataset_config
        
        invalid_config = {
            "name": "test-dataset",
            "pool": "test-pool",
            "type": "INVALID_TYPE"
        }
        
        result = validate_dataset_config(invalid_config)
        assert result is False
