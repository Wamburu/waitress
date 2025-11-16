# serve.py - Production server with Waitress
from waitress import serve
from app import app

def run_production_server():
    """Run the production server with Waitress"""
    print("🚀 MULTI-SESSION IMEI AUTOMATION PRODUCTION SERVER")
    print("=" * 60)
    print("📍 Main URL: http://localhost:8080")
    print("📍 Multi-tab URL: http://localhost:8080/session")
    print("🧵 Threads: 16 (for multiple concurrent sessions)")
    print("⚡ Server: Waitress (Production WSGI)")
    print("🔧 Environment: Production")
    print("🎯 Features: Multiple tabs support, Independent sessions")
    print("=" * 60)
    print("Key capabilities:")
    print("✅ Run multiple IMEI checks simultaneously")
    print("✅ Each tab has independent progress tracking")
    print("✅ Separate browser instances per session")
    print("✅ Automatic session cleanup")
    print("✅ Production-optimized (headless browsers)")
    print("=" * 60)
    
    # Production configuration
    host = '127.0.0.1'
    port = 8080
    threads = 16  # More threads for multiple concurrent sessions
    
    # Start Waitress production server
    serve(
        app,
        host=host,
        port=port,
        threads=threads,
        channel_timeout=300,  # Longer timeout for multiple sessions
        connection_limit=1000,
        asyncore_use_poll=True
    )

if __name__ == '__main__':
    run_production_server()