"""
Blockchain client for interacting with smart contracts
"""
from web3 import Web3
from web3.middleware import geth_poa_middleware
from eth_account import Account
from typing import Optional, Dict, Any, List
import logging
import json

from app.core.config import settings

logger = logging.getLogger(__name__)


class BlockchainClient:
    """
    Web3 client for interacting with Ethereum/Polygon blockchain
    """

    def __init__(self):
        """Initialize Web3 connection"""
        self.w3: Optional[Web3] = None
        self.contract: Optional[Any] = None
        self.contract_address: Optional[str] = None
        self._initialized = False

    def initialize(
        self,
        rpc_url: Optional[str] = None,
        contract_address: Optional[str] = None,
        contract_abi: Optional[List[Dict]] = None
    ):
        """
        Initialize Web3 connection and contract

        Args:
            rpc_url: RPC endpoint URL (defaults to settings)
            contract_address: Smart contract address (defaults to settings)
            contract_abi: Contract ABI (required if using contract)
        """
        try:
            # Use settings or provided values
            rpc_url = rpc_url or settings.POLYGON_RPC_URL
            self.contract_address = contract_address or settings.CONTRACT_ADDRESS

            # Connect to Web3
            self.w3 = Web3(Web3.HTTPProvider(rpc_url))

            # Add PoA middleware for Polygon
            self.w3.middleware_onion.inject(geth_poa_middleware, layer=0)

            # Check connection
            if not self.w3.is_connected():
                raise ConnectionError(f"Failed to connect to {rpc_url}")

            logger.info(f"✓ Connected to blockchain: {rpc_url}")
            logger.info(f"✓ Chain ID: {self.w3.eth.chain_id}")

            # Initialize contract if address and ABI provided
            if self.contract_address and contract_abi:
                self.contract = self.w3.eth.contract(
                    address=Web3.to_checksum_address(self.contract_address),
                    abi=contract_abi
                )
                logger.info(f"✓ Contract initialized: {self.contract_address}")

            self._initialized = True

        except Exception as e:
            logger.error(f"Failed to initialize blockchain client: {str(e)}")
            raise

    def is_connected(self) -> bool:
        """Check if Web3 is connected"""
        return self.w3 is not None and self.w3.is_connected()

    def get_block_number(self) -> int:
        """Get current block number"""
        if not self._initialized:
            raise RuntimeError("Client not initialized")
        return self.w3.eth.block_number

    def get_balance(self, address: str) -> float:
        """
        Get ETH/MATIC balance of an address

        Args:
            address: Wallet address

        Returns:
            Balance in ETH/MATIC
        """
        if not self._initialized:
            raise RuntimeError("Client not initialized")

        checksum_address = Web3.to_checksum_address(address)
        balance_wei = self.w3.eth.get_balance(checksum_address)
        return self.w3.from_wei(balance_wei, 'ether')

    def get_transaction(self, tx_hash: str) -> Dict:
        """
        Get transaction details

        Args:
            tx_hash: Transaction hash

        Returns:
            Transaction details dict
        """
        if not self._initialized:
            raise RuntimeError("Client not initialized")

        try:
            tx = self.w3.eth.get_transaction(tx_hash)
            receipt = self.w3.eth.get_transaction_receipt(tx_hash)

            return {
                "hash": tx_hash,
                "from": tx["from"],
                "to": tx["to"],
                "value": self.w3.from_wei(tx["value"], 'ether'),
                "gas": tx["gas"],
                "gas_price": self.w3.from_wei(tx["gasPrice"], 'gwei'),
                "block_number": receipt["blockNumber"],
                "gas_used": receipt["gasUsed"],
                "status": receipt["status"],  # 1 = success, 0 = failed
                "logs": receipt["logs"]
            }
        except Exception as e:
            logger.error(f"Failed to get transaction {tx_hash}: {str(e)}")
            raise

    def get_token_balance(self, wallet_address: str, project_id: int) -> int:
        """
        Get token balance for a wallet and project

        Args:
            wallet_address: Wallet address
            project_id: Project token ID

        Returns:
            Token balance
        """
        if not self.contract:
            raise RuntimeError("Contract not initialized")

        checksum_address = Web3.to_checksum_address(wallet_address)

        try:
            balance = self.contract.functions.balanceOf(
                checksum_address,
                project_id
            ).call()

            return balance
        except Exception as e:
            logger.error(f"Failed to get token balance: {str(e)}")
            raise

    def get_project_info(self, project_id: int) -> Dict:
        """
        Get project information from contract

        Args:
            project_id: Project token ID

        Returns:
            Project info dict
        """
        if not self.contract:
            raise RuntimeError("Contract not initialized")

        try:
            # This assumes your contract has a getProjectInfo function
            # Adjust according to your actual contract interface
            info = self.contract.functions.getProjectInfo(project_id).call()

            return {
                "project_id": project_id,
                "total_supply": info[0],
                "price": info[1],
                # Add more fields based on your contract
            }
        except Exception as e:
            logger.error(f"Failed to get project info: {str(e)}")
            raise

    def get_events(
        self,
        event_name: str,
        from_block: int = 0,
        to_block: int = None,
        filters: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Get contract events

        Args:
            event_name: Name of the event (e.g., 'TokensMinted')
            from_block: Starting block number
            to_block: Ending block number (defaults to 'latest')
            filters: Event filters (e.g., {'projectId': 1})

        Returns:
            List of event logs
        """
        if not self.contract:
            raise RuntimeError("Contract not initialized")

        try:
            to_block = to_block or 'latest'

            # Get event filter
            event = getattr(self.contract.events, event_name)
            event_filter = event.create_filter(
                fromBlock=from_block,
                toBlock=to_block,
                argument_filters=filters or {}
            )

            # Get all entries
            entries = event_filter.get_all_entries()

            # Format events
            formatted_events = []
            for entry in entries:
                formatted_events.append({
                    "event": event_name,
                    "block_number": entry["blockNumber"],
                    "transaction_hash": entry["transactionHash"].hex(),
                    "args": dict(entry["args"])
                })

            logger.info(f"Found {len(formatted_events)} {event_name} events")
            return formatted_events

        except Exception as e:
            logger.error(f"Failed to get events: {str(e)}")
            raise

    def verify_transaction(self, tx_hash: str) -> bool:
        """
        Verify if a transaction was successful

        Args:
            tx_hash: Transaction hash

        Returns:
            True if transaction was successful
        """
        if not self._initialized:
            raise RuntimeError("Client not initialized")

        try:
            receipt = self.w3.eth.get_transaction_receipt(tx_hash)
            return receipt["status"] == 1
        except Exception as e:
            logger.error(f"Failed to verify transaction: {str(e)}")
            return False

    def wait_for_transaction(self, tx_hash: str, timeout: int = 120) -> Dict:
        """
        Wait for transaction to be mined

        Args:
            tx_hash: Transaction hash
            timeout: Timeout in seconds

        Returns:
            Transaction receipt
        """
        if not self._initialized:
            raise RuntimeError("Client not initialized")

        try:
            receipt = self.w3.eth.wait_for_transaction_receipt(
                tx_hash,
                timeout=timeout
            )

            return {
                "transaction_hash": receipt["transactionHash"].hex(),
                "block_number": receipt["blockNumber"],
                "gas_used": receipt["gasUsed"],
                "status": receipt["status"],
                "success": receipt["status"] == 1
            }
        except Exception as e:
            logger.error(f"Failed waiting for transaction: {str(e)}")
            raise


# Global blockchain client instance
blockchain_client = BlockchainClient()


def get_blockchain_client() -> BlockchainClient:
    """
    Get the global blockchain client instance

    Returns:
        BlockchainClient instance
    """
    return blockchain_client
