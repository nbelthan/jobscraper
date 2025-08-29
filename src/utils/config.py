"""
Configuration management for job scrapers.
"""
import json
import yaml
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import BaseModel


class ProviderConfig(BaseModel):
    """Configuration for a job provider"""
    name: str
    url_template: str
    rate_limit_per_minute: int = 60
    timeout_seconds: int = 30
    requires_company_list: bool = True
    headers: Optional[Dict[str, str]] = None


class ConfigManager:
    """Manages configuration data for scrapers"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(exist_ok=True)
        self._providers_config: Dict[str, ProviderConfig] = {}
        self._company_lists: Dict[str, List[str]] = {}
        self._init_default_configs()

    def _init_default_configs(self):
        """Initialize default configuration files if they don't exist"""
        # Create providers config
        providers_path = self.config_dir / "providers.yaml"
        if not providers_path.exists():
            self._create_default_providers_config(providers_path)
        
        # Load providers config
        self._load_providers_config(providers_path)

    def _create_default_providers_config(self, path: Path):
        """Create default providers configuration"""
        default_config = {
            "greenhouse": {
                "name": "Greenhouse",
                "url_template": "https://boards-api.greenhouse.io/v1/boards/{company}/jobs",
                "rate_limit_per_minute": 100,
                "timeout_seconds": 30,
                "requires_company_list": True
            },
            "lever": {
                "name": "Lever",
                "url_template": "https://api.lever.co/v0/postings/{company}",
                "rate_limit_per_minute": 100,
                "timeout_seconds": 30,
                "requires_company_list": True
            },
            "ashby": {
                "name": "Ashby",
                "url_template": "https://{company}.ashbyhq.com/api/posting.list",
                "rate_limit_per_minute": 60,
                "timeout_seconds": 30,
                "requires_company_list": True
            },
            "workable": {
                "name": "Workable",
                "url_template": "https://apply.workable.com/api/v1/widget/accounts/{company}",
                "rate_limit_per_minute": 60,
                "timeout_seconds": 30,
                "requires_company_list": True
            },
            "recruitee": {
                "name": "Recruitee",
                "url_template": "https://{company}.recruitee.com/api/offers",
                "rate_limit_per_minute": 60,
                "timeout_seconds": 30,
                "requires_company_list": True
            },
            "web3career": {
                "name": "Web3Career",
                "url_template": "https://web3.career/api/v1/jobs",
                "rate_limit_per_minute": 60,
                "timeout_seconds": 30,
                "requires_company_list": False
            },
            "remoteok": {
                "name": "RemoteOK",
                "url_template": "https://remoteok.io/api",
                "rate_limit_per_minute": 60,
                "timeout_seconds": 30,
                "requires_company_list": False
            },
            "getro": {
                "name": "Getro",
                "url_template": "https://api.getro.com/v2/jobs/search",
                "rate_limit_per_minute": 60,
                "timeout_seconds": 30,
                "requires_company_list": False,
                "headers": {
                    "Content-Type": "application/json"
                }
            }
        }
        
        with open(path, 'w') as f:
            yaml.dump(default_config, f, default_flow_style=False)

    def _load_providers_config(self, path: Path):
        """Load providers configuration from YAML"""
        with open(path, 'r') as f:
            config_data = yaml.safe_load(f)
        
        for provider_name, provider_data in config_data.items():
            self._providers_config[provider_name] = ProviderConfig(**provider_data)

    def get_provider_config(self, provider_name: str) -> Optional[ProviderConfig]:
        """Get configuration for a specific provider"""
        return self._providers_config.get(provider_name.lower())

    def get_all_providers(self) -> Dict[str, ProviderConfig]:
        """Get all provider configurations"""
        return self._providers_config

    def load_company_list(self, list_name: str, file_path: Optional[str] = None) -> List[str]:
        """Load a company list from file"""
        if list_name in self._company_lists:
            return self._company_lists[list_name]
        
        if file_path:
            path = Path(file_path)
        else:
            path = self.config_dir / f"{list_name}.json"
        
        if not path.exists():
            return []
        
        with open(path, 'r') as f:
            data = json.load(f)
            if isinstance(data, list):
                companies = data
            elif isinstance(data, dict) and 'companies' in data:
                companies = data['companies']
            else:
                companies = []
        
        self._company_lists[list_name] = companies
        return companies

    def save_company_list(self, list_name: str, companies: List[str], file_path: Optional[str] = None):
        """Save a company list to file"""
        if file_path:
            path = Path(file_path)
        else:
            path = self.config_dir / f"{list_name}.json"
        
        data = {
            "description": f"Company list: {list_name}",
            "companies": companies
        }
        
        with open(path, 'w') as f:
            json.dump(data, f, indent=2)
        
        self._company_lists[list_name] = companies