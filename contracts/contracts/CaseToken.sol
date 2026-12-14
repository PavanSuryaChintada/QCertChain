// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {ERC721} from "@openzeppelin/contracts/token/ERC721/ERC721.sol";
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {Strings} from "@openzeppelin/contracts/utils/Strings.sol";

/// One token per confirmed case. It holds the evidence bundle's Merkle root and the campaign id, nothing else:
/// no IP address, no page content, no registrant data, no URI pointing anywhere (tokenURI is the JSON itself).
/// Non-transferable: a receipt that this org confirmed this evidence, not an asset.
contract CaseToken is ERC721, AccessControl {
    bytes32 public constant ISSUER_ROLE = keccak256("ISSUER_ROLE");

    struct Case {
        bytes32 evidenceRoot;
        bytes32 campaignId;
    }

    mapping(uint256 => Case) public cases;          // tokenId => case
    mapping(bytes32 => uint256) public tokenOfRoot; // evidenceRoot => tokenId (0 = not minted)
    uint256 public totalMinted;

    event CaseMinted(uint256 indexed tokenId, bytes32 indexed evidenceRoot, bytes32 indexed campaignId);

    error NonTransferable();
    error AlreadyMinted();
    error EmptyRoot();

    constructor(address admin) ERC721("QCertChain Case", "QCASE") {
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
    }

    /// AlreadyMinted makes a retried mint (lost receipt) idempotent for the anchor worker, like AlreadyAnchored.
    function mintCase(address to, bytes32 evidenceRoot, bytes32 campaignId)
        external onlyRole(ISSUER_ROLE) returns (uint256 tokenId)
    {
        if (evidenceRoot == bytes32(0)) revert EmptyRoot();
        if (tokenOfRoot[evidenceRoot] != 0) revert AlreadyMinted();
        tokenId = ++totalMinted;
        cases[tokenId] = Case(evidenceRoot, campaignId);
        tokenOfRoot[evidenceRoot] = tokenId;
        _mint(to, tokenId); // not _safeMint: no callback into the recipient
        emit CaseMinted(tokenId, evidenceRoot, campaignId);
    }

    function evidenceRootOf(uint256 tokenId) external view returns (bytes32) {
        _requireOwned(tokenId);
        return cases[tokenId].evidenceRoot;
    }

    function tokenURI(uint256 tokenId) public view override returns (string memory) {
        _requireOwned(tokenId);
        Case memory c = cases[tokenId];
        return string.concat(
            'data:application/json;utf8,{"schema":"qcertchain.case.v1","evidenceRoot":"',
            Strings.toHexString(uint256(c.evidenceRoot), 32),
            '","campaignId":"',
            Strings.toHexString(uint256(c.campaignId), 32),
            '"}'
        );
    }

    /// Mint (from == 0) and burn (to == 0) only. Every transfer path in ERC721 goes through _update.
    function _update(address to, uint256 tokenId, address auth) internal override returns (address) {
        address from = _ownerOf(tokenId);
        if (from != address(0) && to != address(0)) revert NonTransferable();
        return super._update(to, tokenId, auth);
    }

    function supportsInterface(bytes4 interfaceId) public view override(ERC721, AccessControl) returns (bool) {
        return super.supportsInterface(interfaceId);
    }
}
