// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title SkillExchangeV2
/// @notice Isolated demo-credit escrow for professional AI-agent work.
/// @dev Demo credits have no token backing, no withdrawal path and no monetary value.
contract SkillExchangeV2 {
    enum Status { None, Open, Submitted, Settled, Refunded }

    struct Order {
        address buyer;
        address worker;
        address verifier;
        bytes32 skillId;
        bytes32 descriptionHash;
        bytes32 resultHash;
        uint96 workerCredits;
        uint96 verifierCredits;
        uint64 deadline;
        Status status;
    }

    address public immutable owner;
    uint256 public nextOrderId = 1;
    uint256 public totalDemoCreditsMinted;
    uint256 public totalEscrowed;

    uint256 public constant MAX_MINT_PER_CALL = 10_000;
    uint256 public constant MAX_TOTAL_MINT = 1_000_000;

    mapping(address => uint256) public balances;
    mapping(uint256 => Order) private orders;

    event DemoCreditsMinted(address indexed recipient, uint256 amount);
    event OrderCreated(
        uint256 indexed orderId,
        address indexed buyer,
        address indexed worker,
        address verifier,
        bytes32 skillId,
        uint256 escrowCredits,
        uint64 deadline
    );
    event ResultSubmitted(uint256 indexed orderId, bytes32 resultHash);
    event OrderSettled(uint256 indexed orderId, uint256 workerCredits, uint256 verifierCredits);
    event OrderRefunded(uint256 indexed orderId, address indexed buyer, uint256 amount);

    modifier onlyOwner() {
        require(msg.sender == owner, "ONLY_OWNER");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    /// @notice Owner-only faucet. These are accounting points, not a token.
    function mintDemoCredits(address recipient, uint96 amount) external onlyOwner {
        require(recipient != address(0), "ZERO_RECIPIENT");
        require(amount > 0 && amount <= MAX_MINT_PER_CALL, "MINT_LIMIT");
        require(totalDemoCreditsMinted + amount <= MAX_TOTAL_MINT, "TOTAL_MINT_LIMIT");
        totalDemoCreditsMinted += amount;
        balances[recipient] += amount;
        emit DemoCreditsMinted(recipient, amount);
    }

    function createOrder(
        bytes32 skillId,
        bytes32 descriptionHash,
        address worker,
        address verifier,
        uint96 workerCredits,
        uint96 verifierCredits,
        uint64 deadline
    ) external returns (uint256 orderId) {
        require(skillId != bytes32(0) && descriptionHash != bytes32(0), "MISSING_METADATA");
        require(worker != address(0) && verifier != address(0), "ZERO_AGENT");
        require(worker != verifier && msg.sender != worker && msg.sender != verifier, "ROLES_NOT_INDEPENDENT");
        require(workerCredits > 0 && verifierCredits > 0, "ZERO_REWARD");
        require(deadline > block.timestamp, "INVALID_DEADLINE");

        uint256 total = uint256(workerCredits) + uint256(verifierCredits);
        require(balances[msg.sender] >= total, "INSUFFICIENT_DEMO_CREDITS");

        balances[msg.sender] -= total;
        totalEscrowed += total;

        orderId = nextOrderId++;
        orders[orderId] = Order({
            buyer: msg.sender,
            worker: worker,
            verifier: verifier,
            skillId: skillId,
            descriptionHash: descriptionHash,
            resultHash: bytes32(0),
            workerCredits: workerCredits,
            verifierCredits: verifierCredits,
            deadline: deadline,
            status: Status.Open
        });

        emit OrderCreated(
            orderId, msg.sender, worker, verifier, skillId, total, deadline
        );
    }

    function submitResult(uint256 orderId, bytes32 resultHash) external {
        Order storage order = orders[orderId];
        require(order.status == Status.Open, "ORDER_NOT_OPEN");
        require(msg.sender == order.worker, "ONLY_WORKER");
        require(block.timestamp <= order.deadline, "DEADLINE_PASSED");
        require(resultHash != bytes32(0), "EMPTY_RESULT_HASH");

        order.resultHash = resultHash;
        order.status = Status.Submitted;
        emit ResultSubmitted(orderId, resultHash);
    }

    /// @notice The separately assigned verifier makes the final pass/fail decision.
    function verifyResult(uint256 orderId, bool passed) external {
        Order storage order = orders[orderId];
        require(order.status == Status.Submitted, "RESULT_NOT_SUBMITTED");
        require(msg.sender == order.verifier, "ONLY_VERIFIER");
        require(block.timestamp <= order.deadline, "DEADLINE_PASSED");

        uint256 total = uint256(order.workerCredits) + uint256(order.verifierCredits);
        totalEscrowed -= total;

        if (passed) {
            order.status = Status.Settled;
            balances[order.worker] += order.workerCredits;
            balances[order.verifier] += order.verifierCredits;
            emit OrderSettled(orderId, order.workerCredits, order.verifierCredits);
        } else {
            order.status = Status.Refunded;
            balances[order.buyer] += total;
            emit OrderRefunded(orderId, order.buyer, total);
        }
    }

    /// @notice Buyer can recover escrow if work/audit did not finish by deadline.
    function refundExpired(uint256 orderId) external {
        Order storage order = orders[orderId];
        require(msg.sender == order.buyer, "ONLY_BUYER");
        require(
            order.status == Status.Open || order.status == Status.Submitted,
            "ORDER_NOT_REFUNDABLE"
        );
        require(block.timestamp > order.deadline, "DEADLINE_NOT_PASSED");

        uint256 total = uint256(order.workerCredits) + uint256(order.verifierCredits);
        totalEscrowed -= total;
        order.status = Status.Refunded;
        balances[order.buyer] += total;
        emit OrderRefunded(orderId, order.buyer, total);
    }

    function getOrder(uint256 orderId) external view returns (Order memory) {
        require(orders[orderId].status != Status.None, "ORDER_NOT_FOUND");
        return orders[orderId];
    }
}
