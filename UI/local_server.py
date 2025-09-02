# This is a very lightweight "listener" that runs locally.
# Its only job is to receive the "start search" signal from your UI
# and then execute the function in scraper_runner.py.

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import scraper_runner

class RequestHandler(BaseHTTPRequestHandler):
    """
    A custom HTTP request handler with full CORS support to process
    requests from the UI.
    """

    # --- CORS Headers Helper ---
    def _set_cors_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    # --- Handle pre-flight OPTIONS request for CORS ---
    def do_OPTIONS(self):
        self.send_response(200)
        self._set_cors_headers()
        self.end_headers()

    def do_POST(self):
        """
        Handles POST requests to the /scrape endpoint.
        """
        self._set_cors_headers()
        try:
            # Read the content length from the request headers
            content_length = int(self.headers['Content-Length'])
            # Read the request body data
            post_data = self.rfile.read(content_length)
            # Parse the JSON data from the request body
            data = json.loads(post_data.decode('utf-8'))
            
            # Check for the required 'search_query' field
            search_query = data.get('search_query')
            if not search_query:
                self.send_response(400)
                self.end_headers()
                response = {"status": "error", "message": "Invalid request. 'search_query' is required."}
                self.wfile.write(json.dumps(response).encode('utf-8'))
                return

            print(f"Received request to start scraping for: {search_query}")
            
            # Execute the scraper function and get the result
            result = scraper_runner.scrape(search_query)
            
            # Send a response based on the result from the scraper
            if isinstance(result, dict) and result.get("status") == "success":
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps(result).encode('utf-8'))
            else:
                self.send_response(500)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps(result).encode('utf-8'))
        
        except Exception as e:
            self.send_response(500)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            response = {"status": "error", "message": f"Server error: {str(e)}"}
            self.wfile.write(json.dumps(response).encode('utf-8'))
        
        finally:
            self.wfile.flush()

def run_server():
    """
    Starts the local HTTP server to listen for requests.
    """
    server_address = ('127.0.0.1', 9000)
    httpd = HTTPServer(server_address, RequestHandler)
    print(f"Starting local server on port {server_address[1]}...")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        print("Server stopped.")

if __name__ == '__main__':
    run_server()
