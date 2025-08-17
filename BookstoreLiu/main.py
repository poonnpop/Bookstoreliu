from app import app
import logging

if __name__ == '__main__':
    try:
        logging.info("Starting BookflowAdmin server on port 5000...")
        app.run(host='0.0.0.0', port=5000, debug=True)
    except Exception as e:
        logging.error(f"Failed to start server: {e}")
        raise
