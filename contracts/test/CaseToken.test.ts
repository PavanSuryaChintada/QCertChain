import { expect } from "chai";
import { ethers } from "hardhat";

// signer[0] = admin, signer[1] = Bank One SOC (issuer), signer[2] = Bank Two SOC, signer[3] = outsider
async function deployCase() {
  const [admin, org1, org2, rando] = await ethers.getSigners();
  const ct = await (await ethers.getContractFactory("CaseToken")).deploy(admin.address);
  await (await ct.grantRole(await ct.ISSUER_ROLE(), org1.address)).wait();
  return { ct, admin, org1, org2, rando };
}

const ROOT = "0x" + "ab".repeat(32);
const CAMPAIGN = ethers.id("6f1c2a52-0000-4000-8000-000000000001");

describe("CaseToken", () => {
  it("an issuer mints; the event carries the root and campaign", async () => {
    const { ct, org1 } = await deployCase();
    await expect(ct.connect(org1).mintCase(org1.address, ROOT, CAMPAIGN))
      .to.emit(ct, "CaseMinted").withArgs(1n, ROOT, CAMPAIGN);
    expect(await ct.ownerOf(1n)).to.equal(org1.address);
    expect(await ct.tokenOfRoot(ROOT)).to.equal(1n);
  });

  it("anyone without ISSUER_ROLE is refused, the admin included", async () => {
    const { ct, admin, rando, org2 } = await deployCase();
    for (const who of [rando, org2, admin]) {
      await expect(ct.connect(who).mintCase(who.address, ROOT, CAMPAIGN))
        .to.be.revertedWithCustomError(ct, "AccessControlUnauthorizedAccount");
    }
  });

  it("the evidence root round-trips, and tokenURI holds only root, campaign and schema", async () => {
    const { ct, org1 } = await deployCase();
    await (await ct.connect(org1).mintCase(org1.address, ROOT, CAMPAIGN)).wait();
    expect(await ct.evidenceRootOf(1n)).to.equal(ROOT);
    const [root, campaign] = await ct.cases(1n);
    expect(root).to.equal(ROOT);
    expect(campaign).to.equal(CAMPAIGN);
    const uri = await ct.tokenURI(1n);
    const prefix = "data:application/json;utf8,";
    expect(uri.startsWith(prefix)).to.equal(true);
    const meta = JSON.parse(uri.slice(prefix.length));
    expect(meta).to.deep.equal({ schema: "qcertchain.case.v1", evidenceRoot: ROOT, campaignId: CAMPAIGN });
  });

  it("transfers revert: the token is a receipt", async () => {
    const { ct, org1, org2 } = await deployCase();
    await (await ct.connect(org1).mintCase(org1.address, ROOT, CAMPAIGN)).wait();
    await expect(ct.connect(org1).transferFrom(org1.address, org2.address, 1n))
      .to.be.revertedWithCustomError(ct, "NonTransferable");
    await expect(ct.connect(org1)["safeTransferFrom(address,address,uint256)"](org1.address, org2.address, 1n))
      .to.be.revertedWithCustomError(ct, "NonTransferable");
    await (await ct.connect(org1).approve(org2.address, 1n)).wait();
    await expect(ct.connect(org2).transferFrom(org1.address, org2.address, 1n))
      .to.be.revertedWithCustomError(ct, "NonTransferable");
    expect(await ct.ownerOf(1n)).to.equal(org1.address);
  });

  it("one token per evidence root; an empty root is refused", async () => {
    const { ct, org1 } = await deployCase();
    await (await ct.connect(org1).mintCase(org1.address, ROOT, CAMPAIGN)).wait();
    await expect(ct.connect(org1).mintCase(org1.address, ROOT, CAMPAIGN))
      .to.be.revertedWithCustomError(ct, "AlreadyMinted");
    await expect(ct.connect(org1).mintCase(org1.address, ethers.ZeroHash, CAMPAIGN))
      .to.be.revertedWithCustomError(ct, "EmptyRoot");
  });

  it("unknown token ids are refused", async () => {
    const { ct } = await deployCase();
    await expect(ct.tokenURI(7n)).to.be.revertedWithCustomError(ct, "ERC721NonexistentToken");
    await expect(ct.evidenceRootOf(7n)).to.be.revertedWithCustomError(ct, "ERC721NonexistentToken");
  });
});
