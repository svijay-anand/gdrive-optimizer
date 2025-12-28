
# Variables
PYTHON = python3
NPM = npm
BACKEND_LOG ?= /tmp/backend.log
FRONTEND_LOG ?= /tmp/frontend.log

.PHONY: install run-backend run-frontend dev stop status logs clean-logs

# Install dependencies for both backend and frontend
install:
	pip install -r backend/requirements.txt
	cd frontend && $(NPM) install

# Run the backend server
# Usage: make run-backend (logs to /tmp/backend.log by default)
#        make run-backend BACKEND_LOG=custom.log
run-backend:
	@echo "Starting backend server, logging to: $(BACKEND_LOG)"
	@$(PYTHON) -m backend --log-file $(BACKEND_LOG) --reload

# Run the frontend dev server
# Usage: make run-frontend (logs to /tmp/frontend.log by default)
#        make run-frontend FRONTEND_LOG=custom.log
run-frontend:
	@echo "Starting frontend server, logging to: $(FRONTEND_LOG)"
	@cd frontend && $(NPM) run dev > $(FRONTEND_LOG) 2>&1

# Run both backend and frontend in background
# Logs: /tmp/backend.log and /tmp/frontend.log
dev:
	@echo "Starting backend and frontend servers in background..."
	@# Start backend
	@$(PYTHON) -m backend --log-file $(BACKEND_LOG) --reload > /dev/null 2>&1 & \
	BACKEND_SHELL_PID=$$!; \
	sleep 1; \
	BACKEND_PID=$$(pgrep -P $$BACKEND_SHELL_PID | head -1); \
	if [ -z "$$BACKEND_PID" ]; then BACKEND_PID=$$BACKEND_SHELL_PID; fi; \
	echo $$BACKEND_PID > /tmp/backend.pid
	@# Start frontend
	@cd frontend && $(NPM) run dev > $(FRONTEND_LOG) 2>&1 & \
	FRONTEND_SHELL_PID=$$!; \
	sleep 1; \
	FRONTEND_PID=$$(pgrep -f "vite" | head -1); \
	if [ -z "$$FRONTEND_PID" ]; then FRONTEND_PID=$$FRONTEND_SHELL_PID; fi; \
	echo $$FRONTEND_PID > /tmp/frontend.pid
	@# Wait for servers to be ready
	@sleep 2
	@# Verify and report status
	@if [ -f /tmp/backend.pid ] && kill -0 $$(cat /tmp/backend.pid) 2>/dev/null; then \
		echo "✓ Backend started (PID: $$(cat /tmp/backend.pid)), logs: $(BACKEND_LOG)"; \
	else \
		echo "✗ Backend failed to start - check $(BACKEND_LOG)"; \
	fi
	@if [ -f /tmp/frontend.pid ] && kill -0 $$(cat /tmp/frontend.pid) 2>/dev/null; then \
		echo "✓ Frontend started (PID: $$(cat /tmp/frontend.pid)), logs: $(FRONTEND_LOG)"; \
	else \
		echo "✗ Frontend failed to start - check $(FRONTEND_LOG)"; \
	fi
	@echo ""
	@echo "Commands:"
	@echo "  make logs   - Monitor logs"
	@echo "  make status - Check server status"
	@echo "  make stop   - Stop servers"

# Stop both servers
stop:
	@echo "Stopping servers..."
	@# Stop backend
	@STOPPED=0; \
	if [ -f /tmp/backend.pid ]; then \
		PID=$$(cat /tmp/backend.pid); \
		if kill $$PID 2>/dev/null; then \
			echo "✓ Backend stopped (PID: $$PID)"; \
			STOPPED=1; \
		fi; \
		rm -f /tmp/backend.pid; \
	fi; \
	if [ $$STOPPED -eq 0 ]; then \
		if pkill -f "uvicorn backend.main" 2>/dev/null; then \
			echo "✓ Backend stopped (found by process name)"; \
		else \
			echo "✗ Backend not running"; \
		fi; \
	fi
	@# Stop frontend
	@STOPPED=0; \
	if [ -f /tmp/frontend.pid ]; then \
		PID=$$(cat /tmp/frontend.pid); \
		if kill $$PID 2>/dev/null; then \
			echo "✓ Frontend stopped (PID: $$PID)"; \
			STOPPED=1; \
		fi; \
		rm -f /tmp/frontend.pid; \
	fi; \
	if [ $$STOPPED -eq 0 ]; then \
		if pkill -f "vite" 2>/dev/null; then \
			echo "✓ Frontend stopped (found by process name)"; \
		else \
			echo "✗ Frontend not running"; \
		fi; \
	fi
	@echo "All servers stopped"

# Check server status
status:
	@echo "Server Status:"
	@echo "─────────────────────────────────────"
	@# Check backend
	@RUNNING=0; \
	if [ -f /tmp/backend.pid ]; then \
		PID=$$(cat /tmp/backend.pid); \
		if kill -0 $$PID 2>/dev/null; then \
			echo "✓ Backend:  Running (PID: $$PID)"; \
			RUNNING=1; \
		else \
			rm -f /tmp/backend.pid; \
		fi; \
	fi; \
	if [ $$RUNNING -eq 0 ]; then \
		PID=$$(pgrep -f "uvicorn backend.main" | head -1); \
		if [ -n "$$PID" ]; then \
			echo "✓ Backend:  Running (PID: $$PID) [PID file missing]"; \
			echo $$PID > /tmp/backend.pid; \
		else \
			echo "✗ Backend:  Stopped"; \
		fi; \
	fi
	@# Check frontend
	@RUNNING=0; \
	if [ -f /tmp/frontend.pid ]; then \
		PID=$$(cat /tmp/frontend.pid); \
		if kill -0 $$PID 2>/dev/null; then \
			echo "✓ Frontend: Running (PID: $$PID)"; \
			RUNNING=1; \
		else \
			rm -f /tmp/frontend.pid; \
		fi; \
	fi; \
	if [ $$RUNNING -eq 0 ]; then \
		PID=$$(pgrep -f "vite" | head -1); \
		if [ -n "$$PID" ]; then \
			echo "✓ Frontend: Running (PID: $$PID) [PID file missing]"; \
			echo $$PID > /tmp/frontend.pid; \
		else \
			echo "✗ Frontend: Stopped"; \
		fi; \
	fi
	@echo ""
	@echo "Log files:"
	@echo "  Backend:  $(BACKEND_LOG)"
	@echo "  Frontend: $(FRONTEND_LOG)"

# Monitor logs in real-time
logs:
	@echo "Monitoring logs (Ctrl+C to stop)..."
	@tail -f $(BACKEND_LOG) $(FRONTEND_LOG)

# Clean log files
clean-logs:
	@echo "Cleaning log files..."
	@rm -f $(BACKEND_LOG) $(FRONTEND_LOG)
	@echo "Log files removed"
