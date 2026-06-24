# Contributing to Gold Notifier

Thank you for your interest in contributing!

## Getting Started

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/your-username/gold-notifier.git
   cd gold-notifier
   ```
3. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
4. Create a `.env` file:
   ```bash
   cp .env.example .env
   ```
5. Run in demo mode (no API key needed):
   ```bash
   GOLD_PRICE_PROVIDER=demo python main.py
   ```

## Development Guidelines

### Code Style
- Follow PEP 8
- Use type hints for function signatures
- Keep functions focused and small
- Use `async/await` consistently (the bot is fully async)

### Project Structure
- **Commands** go in `src/handlers/commands.py`
- **Callback queries** go in `src/handlers/callbacks.py`
- **Business logic** goes in `src/services/`
- **Database queries** go in `src/database/manager.py`
- **Message formatting** goes in `src/utils/formatters.py`
- **Constants** (countries, karats, etc.) go in `src/utils/constants.py`

### Adding Features

1. Create a branch: `git checkout -b feature/your-feature`
2. Implement the feature
3. Add tests in `tests/`
4. Update `BOT_COMMANDS` in `constants.py` if adding a new command
5. Update `README.md` with the new command/feature
6. Submit a pull request

### Adding a Country
1. Add to `COUNTRIES` in `src/utils/constants.py`
2. Add currency symbol to `CURRENCY_SYMBOLS` if new
3. That's it — everything else is derived

### Adding a Price Provider
1. Add a fetch method in `src/services/price_fetcher.py`
2. Must return the same dict format as `_fetch_goldapi()`
3. Add to the provider switch in `fetch_gold_usd()`
4. Document the new provider in README.md

## Pull Request Process

1. Ensure your code works with `python main.py` (at least in demo mode)
2. Run tests: `python -m pytest tests/ -v`
3. Describe what your PR does and why
4. Link any relevant issues

## Reporting Issues

- Use GitHub Issues
- Include: what you did, what you expected, what happened
- Include Python version and OS
- Include relevant log output (set `LOG_LEVEL=DEBUG`)

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
