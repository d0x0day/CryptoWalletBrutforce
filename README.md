# 💰 CryptoWalletBrutforce 💰
# Bitcoin Wallet Mnemonic Phrase Generator and Balance Checker 🕵️‍♂️

This project is a Python-based tool for generating Bitcoin wallet mnemonic phrases (BIP39 standard) and checking the balances of the derived Bitcoin addresses. It supports the use of proxies for anonymity 🛡️ and utilizes multithreading for faster processing 🚀.

## ✨ Features ✨

•   **Mnemonic Phrase Generation:** Generates BIP39 compliant mnemonic phrases using a customizable wordlist. 📝
•   **Address Derivation:** Derives Bitcoin addresses from generated mnemonic phrases using the standard derivation path (m/44'/0'/0'/0/0). 🔑
•   **Balance Checking:** Checks the balance of derived Bitcoin addresses using the blockchain.info API. ⚖️
•   **Proxy Support:** Supports the use of HTTP/HTTPS proxies for enhanced anonymity and to bypass rate limiting. 🌐 Proxies can be loaded from `proxies.txt`, `proxy.txt`, or `proxies.json` files.
•   **Multithreading:** Utilizes multithreading for faster phrase generation and balance checking. 🧵 Adjustable thread count.
•   **Result Logging:** Saves wallets with balances to `results/wet [d0x0day].txt` and wallets without balances (optionally) to `results/dry [d0x0day].txt`. 📁
•   **User-Friendly Interface:** Provides a command-line interface for easy configuration and execution. 💻

## ⚙️ Requirements ⚙️

•   Python 3.7+ 🐍
•   The following Python libraries (install with `pip install -r requirements.txt`):
    •   `requests`
    •   `mnemonic`
    •   `bip32utils`
    •   `colorama`
    •   `art`

## 🛠️ Installation 🛠️

1.  Clone the repository:

```
  git clone https://github.com/d0x0day/CryptoWalletBrutforce.git
  cd [repository directory]
```

2. Install the required Python packages:

  
```
  pip install -r requirements.txt
```

▌🚀 Usage 🚀

1. (Optional) Configure Proxies:
  •  Edit proxies.json file with a list of HTTP/HTTPS proxies, the proxies array in proxies.json.
  •  The format should be [protocol://][username:password@]host[:port]. For example: http://127.0.0.1:8080 or http://user:pass@192.168.1.100:3128.
2. Run the script:

  On Linux:
  
```
  python3 main.py
```

  On Windows:
```
  python main.py
```

3. Follow the prompts to configure the number of threads, whether to use proxies, and whether to save empty wallets. ✍️

▌⚙️ Configuration ⚙️

The following settings can be configured through the command-line interface:

•  Number of Threads: Determines the number of threads to use for concurrent processing. 🧵
•  Use Proxies: Enables or disables the use of proxies. 🌐
•  Save Empty Wallets: Determines whether to save wallets with zero balance to a file. 📁

▌🏛️ Architecture 🏛️

The application is structured as follows:

•  main.py: The main script that handles user input, thread creation, and result saving. 🚦
•  Bip39Gen.py: (Modified and improved from original) Contains the Bip39Generator class, responsible for generating mnemonic phrases and deriving addresses. Includes robust error handling and improved code clarity. ✨
•  requirements.txt: Lists the required Python packages. 📚
•  results/: Directory where results (wallets with and without balances) are saved. 📁

▌🤝 Contributing 🤝

Contributions are welcome! Please submit pull requests with clear descriptions of your changes. Consider the following before contributing:

•  Adhere to PEP 8 style guidelines. 📏
•  Write clear and concise commit messages. ✍️
•  Include unit tests for any new functionality. ✅

▌⚠️ Disclaimer ⚠️

This tool is for educational and research purposes only. I am not responsible for any misuse or illegal activities performed using this tool. Use at your own risk. 🚫

▌📄 Project Documentation: Bitcoin Wallet Mnemonic Phrase Generator 📄

This document provides supplementary information about the design decisions and technical aspects of the Bitcoin wallet mnemonic phrase generator.

1. Proxy Handling:
  The application supports proxy usage to protect the user's IP address and avoid rate limiting from blockchain.info. The proxy functionality is implemented with the requests library. The get_next_proxy() function manages the rotation of proxies from the loaded list.

  Rationale: Using proxies is crucial for maintaining anonymity and ensuring the application's reliability, especially when making a large number of requests to the blockchain.info API. Error handling is implemented to gracefully handle non-functional proxies. 🛡️

2. Multithreading Implementation:

  The application utilizes the threading module to implement multithreading, enabling parallel processing of mnemonic phrase generation and balance checking. A global lock (PRINT_LOCK) is used to synchronize access to shared resources, such as console output and file writing, to prevent race conditions and ensure data integrity.

  Rationale: Multithreading significantly improves the application's performance by distributing the workload across multiple CPU cores. Proper synchronization mechanisms are essential to avoid data corruption and ensure consistent results. 🧵

3. BIP39 Wordlist Handling:
  The application attempts to download the BIP39 English wordlist from the official GitHub repository. If the download fails (e.g., due to network connectivity issues), a local copy of the wordlist is used as a fallback.

  Rationale: Using the official BIP39 wordlist ensures compliance with the standard and maximizes compatibility with other BIP39-compatible wallets. The fallback mechanism provides resilience in case of network outages. 📝

4. Error Handling:
  Comprehensive error handling is implemented throughout the application to gracefully handle potential issues, such as network errors, JSON parsing errors, and file I/O errors. Error messages are logged to the console to provide users with informative feedback.

  Rationale: Robust error handling is essential for creating a reliable and user-friendly application. It prevents unexpected crashes and provides users with guidance on how to resolve issues. 🐛➡️✅

Contact:
If you have any questions or suggestions, please feel free to contact me.

[d0x0day](https://t.me/d0x0day) 💬
