let currentAccount = null;
let transactions = [];

class BankAccount {
    constructor(name, initialDeposit) {
        this.accountNumber = Math.floor(Math.random() * 100000);
        this.name = name;
        this.balance = initialDeposit;
        this.transactions = [];
        this.addTransaction(`Account created with {initialDeposit}`);
    }

    deposit(amount) {
        if (amount <= 0) return "Invalid amount";
        this.balance += amount;
        this.addTransaction(`Deposited{amount}`);
        return `Deposited amount.Newbalance:{amount}. New balance:amount.Newbalance:{this.balance}`;
    }

    withdraw(amount) {
        if (amount <= 0) return "Invalid amount";
        if (amount > this.balance) return "Insufficient funds!";
        this.balance -= amount;
        this.addTransaction(`Withdrew amount‘);return‘Withdrew{amount}`);
        return `Withdrewamount‘);return‘Withdrew{amount}. New balance: {this.balance}`;
    }

    addTransaction(description) {
        const transaction = {
            date: new Date().toLocaleString(),
            description: description
        };
        this.transactions.push(transaction);
    }

    getInfo() {
        return {
            accountNumber: this.accountNumber,
            name: this.name,
            balance: this.balance
        };
    }
}

function createAccount() {
    const name = document.getElementById('accName').value;
    const deposit = parseFloat(document.getElementById('initialDeposit').value);
    
    if (!name || !deposit) {
        alert('Please fill all fields');
        return;
    }

    currentAccount = new BankAccount(name, deposit);
    updateDisplay();
    document.getElementById('accName').value = '';
    document.getElementById('initialDeposit').value = '';
    alert('Account created successfully!');
}

function deposit() {
    if (!currentAccount) {
        alert('Create an account first!');
        return;
    }
    const amount = parseFloat(document.getElementById('amount').value);
    const result = currentAccount.deposit(amount);
    updateDisplay();
    document.getElementById('amount').value = '';
    alert(result);
}

function withdraw() {
    if (!currentAccount) {
        alert('Create an account first!');
        return;
    }
    const amount = parseFloat(document.getElementById('amount').value);
    const result = currentAccount.withdraw(amount);
    updateDisplay();
    document.getElementById('amount').value = '';
    alert(result);
}

function updateDisplay() {
    if (!currentAccount) return;
    
    const info = currentAccount.getInfo();
    document.getElementById('accountDisplay').innerHTML = `
        <p><strong>Account Number:</strong> ${info.accountNumber}</p>
        <p><strong>Name:</strong> ${info.name}</p>
        <p><strong>Balance:</strong>{info.balance.toFixed(2)}</p>
    `;

    const transactionList = document.getElementById('transactionList');
    transactionList.innerHTML = '';
    currentAccount.transactions.slice().reverse().forEach(t => {
        const li = document.createElement('li');
        li.textContent = `t.date−{t.date} -t.date−{t.description}`;
        transactionList.appendChild(li);
    });
}
