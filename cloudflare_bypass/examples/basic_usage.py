from cloudflare_bypass import CloudflareBypass

def main():
    # Create bypass instance
    bypass = CloudflareBypass(
        headless=False,     # Show browser window
        timeout=60000,      # 60 seconds timeout
        wait_time=15,       # Wait up to 15 seconds for challenge
        save_html=True      # Save page HTML to file
    )
    
    # Test URLs
    urls_to_test = [
        "https://nowsecure.nl/",
        # Add more test URLs here
    ]
    
    for url in urls_to_test:
        print(f"\nTesting URL: {url}")
        result = bypass.bypass(url)
        
        if result.success:
            print("\nBypass successful!")
            print(f"Page title: {result.title}")
            print(f"Total cookies: {len(result.cookies)}")
            print("Cloudflare Cookies:")
            for cookie in result.cookies:
                if any(k in cookie['name'].lower() for k in ['cf_', 'cloudflare']):
                    print(f"  {cookie['name']}: {cookie['value']}")
        else:
            print(f"\nBypass failed: {result.error}")

if __name__ == "__main__":
    main()